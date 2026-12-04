"""Replay trace-only next-use eviction under the pinned Prune key geometry."""

import argparse
from functools import cache
from gzip import decompress
from hashlib import sha256
from itertools import combinations
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from experiments import replay_prune_session_trace as b182
from experiments.execution_provenance import file_sha256, require, strict_json


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/337-prune-key-next-use-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-337-prune-key-next-use.json"
TRACE = ROOT / "benchmarks/prune-pinned-session-key-traces.json.gz"
ENDPOINTS = ROOT / "benchmarks/prune-pinned-session-key-endpoints.json"
PIN = "92f74869e20f9c9b07b7cb6cd7938004769234ed"
SCHEDULE_SHA = "a1b379e1b358fc792ab421999b314d52161eefacd19b6e800c421535cccda947"
SCHEDULE_SOURCE = "backends/rnsckks/key_schedule.go"
PLAN = "security/results/stories-session/n18-packed-50bit-p16-plan.json"
ACTIVE_LRU = "active-level-lru"
ACTIVE_NEXT = "active-level-farthest-next-use"
PREFIX_LRU = "prefix-compatible-lru-model"
PREFIX_NEXT = "prefix-compatible-farthest-next-use-model"
POLICIES = (ACTIVE_LRU, ACTIVE_NEXT, PREFIX_LRU, PREFIX_NEXT)


def prefix_mapping(keys, budget):
    max_q = {}
    for galois, q in keys:
        max_q[galois] = max(q, max_q.get(galois, 0))
    return [(g, max_q[g] if b182.payload(max_q[g]) <= budget else q) for g, q in keys]


def simulate(accesses, sizes, budget, use_future):
    latest, future = {}, []
    for i in range(len(accesses)-1, -1, -1):
        key = accesses[i]
        future.append(latest.get(key, len(accesses)))
        latest[key] = i
    next_use = future[::-1]

    retained = {}
    resident = peak = bypass_peak = 0
    counts = dict.fromkeys(("Hits", "Misses", "Evictions", "Bypasses", "UploadBytes"), 0)
    bypass_bytes = 0
    for i, key in enumerate(accesses):
        rank = (next_use[i] if use_future else -i, -i)
        size = sizes[key]
        if key in retained:
            counts["Hits"] += 1
            retained[key] = rank
            continue
        counts["Misses"] += 1
        counts["UploadBytes"] += size
        if size > budget:
            counts["Bypasses"] += 1
            bypass_bytes += size
            bypass_peak = max(bypass_peak, resident+size)
            continue
        while resident+size > budget:
            blocked = max(retained, key=retained.__getitem__)
            resident -= sizes[blocked]
            del retained[blocked]
            counts["Evictions"] += 1
        require(resident+size <= budget, "fitting miss exceeded its live key cap")
        resident += size
        retained[key] = rank
        peak = max(peak, resident)
    require(resident == sum(sizes[k] for k in retained) and counts["Hits"]+counts["Misses"] == len(accesses),
            "inconsistent public replay")
    return {"counters": {**counts, "Bytes": resident, "PeakBytes": peak},
            "modeled_peak_fitting_live_key_bytes": peak, "modeled_bypass_upload_bytes": bypass_bytes,
            "modeled_peak_retained_plus_bypass_bytes": bypass_peak,
            "modeled_peak_concurrent_key_payload_bytes": max(peak, bypass_peak)}


def controls():
    # Exact exhaustive eviction choices in a tiny weighted example with forced admissions.
    accesses, sizes, budget = tuple("ABCBA"), {"A": 2, "B": 1, "C": 1}, 3

    @cache
    def optimum(index, retained):
        if index == len(accesses):
            return 0
        key = accesses[index]
        if key in retained:
            return optimum(index+1, retained)
        size = sizes[key]
        if size > budget:
            return size+optimum(index+1, retained)
        return size + min(optimum(index+1, frozenset((*group, key)))
                          for count in range(len(retained)+1) for group in combinations(retained, count)
                          if size+sum(sizes[a] for a in group) <= budget)

    far = simulate(accesses, sizes, budget, True)["counters"]["UploadBytes"]
    exact = optimum(0, frozenset())
    require((far, exact) == (6, 5), "weighted byte counterexample differs")
    bypass = simulate(tuple("ABXA"), {**sizes, "X": 4}, budget, True)
    require((bypass["counters"]["Hits"], bypass["counters"]["Bypasses"], bypass["counters"]["PeakBytes"],
             bypass["modeled_peak_retained_plus_bypass_bytes"]) == (1, 1, 3, 7),
            "oversize bypass modifies the retained bank or hides the one-off live key")
    return {"weighted_counterexample": {"trace": list(accesses), "sizes": sizes, "capacity": budget,
                                         "next_use_upload_bytes": far, "exhaustive_optimal_upload_bytes": exact},
            "bypass_example": bypass}


def replay():
    raw = decompress(TRACE.read_bytes())
    trace_sha = sha256(raw).hexdigest()
    require(trace_sha == "3dc58c843b815256b9451ce0d8773fa04344a837cb887e60deb85d649bd019d5",
            "unexpected B182 raw public trace")
    old = b182.verify(ROOT)
    traces = strict_json(raw)
    result = {}
    for label in b182.LABELS:
        keys = b182.cache_keys(traces[label])
        cases = {}
        for budget in b182.BUDGETS:
            prefix = prefix_mapping(keys, budget)
            sizes = {key: b182.payload(key[1]) for key in set(keys) | set(prefix)}
            rows = {policy: simulate(prefix if policy.startswith("prefix") else keys, sizes, budget,
                                     "next-use" in policy) for policy in POLICIES}
            expected, _ = b182.replay_cache(keys, budget)
            require(rows[PREFIX_LRU]["counters"] == expected, "B182 prefix LRU counter drift")
            cases[str(budget)] = rows
        result[label] = cases
    stock = result[b182.STOCK]
    decisions = {}
    for before, after in ((ACTIVE_LRU, ACTIVE_NEXT), (PREFIX_LRU, PREFIX_NEXT)):
        old_new = [(stock[str(b)][before], stock[str(b)][after]) for b in b182.BUDGETS]
        deltas = [a["counters"]["UploadBytes"]-c["counters"]["UploadBytes"] for a, c in old_new]
        first_a, first_c = old_new[0]
        passes = (20*deltas[0] >= first_a["counters"]["UploadBytes"] and
                  first_c["modeled_peak_concurrent_key_payload_bytes"] <= first_a["modeled_peak_concurrent_key_payload_bytes"] and
                  all(x >= 0 for x in deltas[1:]))
        decisions[after] = {"primary_pass": passes, "stock_saved_upload_bytes_in_capacity_order": deltas}
    return {"schema": "mollu/batch-337/prune-key-next-use/v1", "prune_public_revision": PIN,
            "pinned_go_schedule_sha256": SCHEDULE_SHA, "public_plan_sha256": b182.PLAN_SHA,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in (SPEC, Path(__file__), ENDPOINTS)},
            "uncompressed_trace_sha256": trace_sha, "ring_degree": b182.N, "auxiliary_limbs": b182.P, "word_bytes": 8,
            "old_pair_order_gate": old, "models": result, "decisions": decisions, "small_controls": controls()}


GO_RUNNER = """
package main

import (
    "encoding/json"
    "os"
    "strconv"
)

type PackedKeyAccess struct {
    Galois uint64 `json:"galois"`
    QLimbs int `json:"q_limbs"`
}
type CacheStats struct {
    Hits, Misses, Evictions, Bypasses uint64
    Bytes, PeakBytes, UploadBytes uint64
}

func main() {
    const n, p = 262144, 16
    var traces map[string][]PackedKeyAccess
    if err := json.NewDecoder(os.Stdin).Decode(&traces); err != nil { panic(err) }
    out := map[string]map[string]map[string]CacheStats{}
    for name, accesses := range traces {
        byBudget := map[string]map[string]CacheStats{}
        for _, cap := range []uint64{768<<20, 32<<30, 64<<30} {
            counters := map[string]CacheStats{}
            for _, policy := range []PackedKeyPolicy{ActiveLRU, ActiveNextUse, PrefixLRU} {
                value, err := SimulatePackedKeyCache(accesses, n, p, 8, cap, policy)
                if err != nil { panic(err) }
                counters[string(policy)] = value
            }
            largest := map[uint64]int{}
            for _, a := range accesses {
                if a.QLimbs > largest[a.Galois] { largest[a.Galois] = a.QLimbs }
            }
            prefix := append([]PackedKeyAccess(nil), accesses...)
            for i, a := range prefix {
                prefix[i].QLimbs = PackedKeyBackingQLimbs(n, a.QLimbs, largest[a.Galois], p, 8, cap)
            }
            value, err := SimulatePackedKeyCache(prefix, n, p, 8, cap, ActiveNextUse)
            if err != nil { panic(err) }
            counters["prefix-compatible-farthest-next-use-model"] = value
            byBudget[strconv.FormatUint(cap, 10)] = counters
        }
        out[name] = byBudget
    }
    if err := json.NewEncoder(os.Stdout).Encode(out); err != nil { panic(err) }
}
"""


def pinned_check(prune, receipt):
    git = ["git", "-C", str(prune), "show"]
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0", "GOTOOLCHAIN": "local", "GOPROXY": "off",
           "GO111MODULE": "off", "GOMAXPROCS": "1", "GOSUMDB": "off"}
    schedule = subprocess.check_output([*git, f"{PIN}:{SCHEDULE_SOURCE}"], env=env)
    plan = subprocess.check_output([*git, f"{PIN}:{PLAN}"], env=env)
    require(sha256(schedule).hexdigest() == SCHEDULE_SHA and schedule.startswith(b"package rnsckks\n"),
            "pinned Go source changed")
    with TemporaryDirectory(prefix="mollu-b337-") as scratch:
        root = Path(scratch)
        (root / "plan.json").write_bytes(plan)
        (root / "cache.go").write_bytes(schedule.replace(b"package rnsckks\n", b"package main\n", 1))
        (root / "runner.go").write_text(GO_RUNNER)
        b182.verify(ROOT, root / "plan.json")
        official = strict_json(subprocess.check_output(
            ["go", "run", "cache.go", "runner.go"], cwd=root, input=decompress(TRACE.read_bytes()), env=env))
    for label, by_budget in receipt["models"].items():
        for budget, policies in by_budget.items():
            require(official[label][budget] == {k: v["counters"] for k, v in policies.items()},
                    f"pinned Go cache behaves differently on {label} at {budget}")
    stock_policies = strict_json(plan)["resources"]["native_refresh_schedule_resources"]["packed_key_policy_simulations"]
    stock = receipt["models"][b182.STOCK]
    require(all(stock[str(r["retained_key_budget_bytes"])][r["policy"]]["counters"] == r["simulated_counters"]
                for r in stock_policies), "stock counters differ from the Prune published plan")
    print("Replayed 36 policy/cap/trace tuples with pinned Go and audited public stock counters", file=sys.stderr)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prune-checkout", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = replay()
    if args.prune_checkout:
        pinned_check(args.prune_checkout, result)
    output = json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(output == ARCHIVE.read_text(), "archived B337 replay differs")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
