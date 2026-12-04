"""Replay 160 persistent and 32 batch slots on the source-bound B340 trace."""

import argparse
from array import array
from collections import Counter
from functools import cache
from gzip import decompress
from hashlib import sha256
from heapq import heappop, heappush
from itertools import combinations
import json
from math import prod
from pathlib import Path

from experiments import replay_b337_prune_key_cache as b337
from experiments import replay_b338_prune_key_slabs as b338
from experiments import replay_b340_prune_cross_prefix as b340
from experiments import replay_b343_prune_dispatch as b343
from experiments import replay_prune_session_trace as b182
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b266_bgv_row_pair import center


ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "research/batches/344-prune-reserved-batch-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-344-prune-reserved-batch.json"
B343_SHA = "bfb1e2764b761d9719798a4e0f0449c61baef0833f47d63c56a5bdd9d4c067ab"
PERSISTENT, BATCH = 160, 32
SLAB = b338.SLAB


def next_gadgets(keys, decks, page_count):
    count = sum(len(decks[shape]) for shape in keys)
    future_use = [len(keys)] * page_count
    future_at = array("I", [len(keys)]) * count
    i = count
    for g in range(len(keys)-1, -1, -1):
        for p in reversed(decks[keys[g]]):
            i -= 1
            future_at[i], future_use[p] = future_use[p], g
    require(i == 0, "future gadget offsets differ")
    return future_use, future_at


def replay_slot_policy(keys, decks, page_count, persistent, batch, consume=None):
    require(persistent > 0 and batch > 0, "both slot ownership classes must exist")
    cap = persistent+batch
    future_use, future_at = next_gadgets(keys, decks, page_count)
    held, contents, epochs = {}, [None]*cap, [0]*cap
    free_persistent, free_batch = list(range(persistent)), list(range(persistent, cap))
    persistent_owner = [s < persistent for s in range(cap)]
    hits = misses = i = peak = evicted = promoted = dropped = used = 0
    arithmetic, lengths = Counter(), Counter()
    first_promotion = None

    def check_owners(active):
        require(len(held)+len(free_persistent) == persistent and active+len(free_batch) == batch,
                "the slot ownership quotas do not close")
        require(len(held)+active <= cap, "occupied key slots exceeded the cap")

    def execute(label, g, group):
        nonlocal used
        require(0 < len(group) <= batch, "bad descriptor batch")
        arithmetic[label] += 1
        lengths[len(group)] += 1
        pending = [(page, slot, epochs[slot]) for page, slot in group]
        for p, slot, epoch in pending:
            require(contents[slot] == p and epochs[slot] == epoch and persistent_owner[slot] == (label == "hit"),
                    "arithmetic references stale or wrong-owner key material")
            if consume:
                consume(g, p)
            used += 1

    for g, shape in enumerate(keys):
        demand = decks[shape]
        found, absent = [], []
        for p in demand:
            future_use[p] = future_at[i]
            i += 1
            if p in held:
                found.append((p, held[p]))
            else:
                absent.append(p)
        hits += len(found)
        misses += len(absent)
        for k in range(0, len(found), batch):
            execute("hit", g, found[k:k+batch])
        pool = sorted(set(held).union(demand), key=lambda p: (future_use[p], p))
        retain = set(pool[:persistent])
        for p in sorted(set(held) - retain):
            slot = held.pop(p)
            require(persistent_owner[slot] and contents[slot] == p, "wrong persistent eviction")
            contents[slot] = None
            heappush(free_persistent, slot)
            evicted += 1
        check_owners(0)
        for k in range(0, len(absent), batch):
            chunk = absent[k:k+batch]
            group = []
            for p in chunk:
                slot = heappop(free_batch)
                require(contents[slot] is None and not persistent_owner[slot], "upload reused an active batch slot")
                contents[slot] = p
                epochs[slot] += 1
                require(epochs[slot] < 1 << 32, "slot epoch outgrows descriptor")
                group.append((p, slot))
            check_owners(len(group))
            peak = max(peak, len(held)+len(group))
            execute("miss", g, group)
            for p, slot in group:
                if p in retain:
                    vacant = heappop(free_persistent)
                    require(contents[vacant] is None and persistent_owner[vacant], "promotion needs a vacant persistent owner")
                    persistent_owner[slot], persistent_owner[vacant] = True, False
                    held[p] = slot
                    heappush(free_batch, vacant)
                    promoted += 1
                    if first_promotion is None:
                        first_promotion = {"gadget": g, "page": p, "filled_batch_slot": slot,
                                           "vacant_persistent_slot": vacant, "uploaded_and_consumed_before_swap": True}
                else:
                    contents[slot] = None
                    heappush(free_batch, slot)
                    dropped += 1
        require(held.keys() == retain, "executed exit state differs from the picked state")
        check_owners(0)
    calls = sum(arithmetic.values())
    require(used == i == hits+misses and used == sum(k*v for k, v in lengths.items())
            and misses == promoted+dropped and promoted == evicted+len(held), "residency or invocation counters differ")
    return {"gadgets": len(keys), "demands": used, "hits": hits, "misses": misses, "persistent_evictions": evicted,
            "ownership_swaps": promoted, "batch_releases": dropped, "peak_live_slots": peak,
            "end_persistent_slots": len(held), "first_promotion": first_promotion,
            "arithmetic_calls": calls, "arithmetic_calls_by_batch_kind": arithmetic, "batch_length_histogram": lengths,
            "key_upload_calls": misses, "descriptor_upload_calls": calls, "transfer_plus_arithmetic_calls": misses+2*calls}


def traced():
    require(file_sha256(b340.ARCHIVE) == b343.B340_SHA and file_sha256(b343.ARCHIVE) == B343_SHA
            and file_sha256(b337.ARCHIVE) == b338.B337_HASH, "a bound comparison receipt changed")
    raw = decompress(b337.TRACE.read_bytes())
    require(sha256(raw).hexdigest() == strict_json(b337.ARCHIVE.read_bytes())["uncompressed_trace_sha256"],
            "the fixed public trace changed")
    control, fixed = (strict_json(path.read_bytes()) for path in (b340.ARCHIVE, b343.ARCHIVE))
    b340_traces = control["fixed_order_cache"]["traces"]
    b343_traces = fixed["trace_replay"]["traces"]
    basis, family = control["binding"]["basis"], control["binding"]["families"]
    traces = strict_json(raw)
    outcomes = {}
    for label in b182.LABELS:
        ops = b182.cache_keys(traces[label])
        decks, page_count = b340.decks_for(ops, basis, family, True)
        require(all(len(set(pages)) == len(pages) for pages in decks.values()), "duplicate page within a demand deck")
        new = replay_slot_policy(ops, decks, page_count, PERSISTENT, BATCH)
        b340_shape = b340_traces[label]["new_replay"]
        b343_shape = b343_traces[label]
        require(new["gadgets"] == b340_shape["requests"] and new["demands"] == b340_shape["slab_occurrences"]
                and new["peak_live_slots"]*SLAB <= b338.BUDGET, "gadget demand count or cap changed")
        uploads = new["misses"]*SLAB
        old_calls = b340_shape["misses"] + b340_shape["slab_occurrences"]
        fixed_calls = b343_shape["other_accounting"]["existing_slab_upload_calls"] + 2*b343_shape["batched_arithmetic_calls"]
        outcomes[label] = {"replay": new, "peak_live_key_bytes": new["peak_live_slots"]*SLAB,
                           "b337_key_upload_bytes": b340_traces[label]["b337_whole_key_bytes"],
                           "b340_key_upload_bytes": b340_shape["upload_bytes"],
                           "b340_immediate_arithmetic_calls": b340_shape["slab_occurrences"],
                           "b343_fixed_arithmetic_calls": b343_shape["batched_arithmetic_calls"],
                           "b343_fixed_arithmetic_lower_bound": b343_shape["minimum_arithmetic_calls_from_adjacent_separators"],
                           "b340_transfer_plus_arithmetic_calls": old_calls, "b343_transfer_plus_arithmetic_calls": fixed_calls,
                           "key_upload_bytes": uploads, "host_gather_read_bytes": uploads, "host_gather_write_bytes": uploads,
                           "host_gather_source_runs": 2*new["misses"], "single_host_gather_storage_bytes": SLAB,
                           "descriptor_upload_bytes": new["demands"]*b343.DESCRIPTOR_BYTES,
                           "descriptor_storage_on_each_host_and_device": BATCH*b343.DESCRIPTOR_BYTES}
    stock = outcomes[b182.STOCK]
    gates = {"stock_five_percent_key_bytes": 20*stock["key_upload_bytes"] <= 19*stock["b337_key_upload_bytes"],
             "other_trace_key_bytes": all(o["key_upload_bytes"] <= o["b337_key_upload_bytes"]
                                          for k, o in outcomes.items() if k != b182.STOCK),
             "stock_ninety_percent_arithmetic": 10*stock["replay"]["arithmetic_calls"] <= stock["b340_immediate_arithmetic_calls"],
             "physical_payload": all(o["peak_live_key_bytes"] <= b338.BUDGET for o in outcomes.values())}
    return {"traces": outcomes, "gates": gates, "candidate_meets_all_modeled_gates": all(gates.values())}


def tiny():
    n, q, p = 4, (17, 41, 89), (73, 97)
    keys, persistent, batch = ((0, 3), (0, 2), (0, 3), (1, 2), (1, 2), (0, 3), (0, 2)), 3, 2
    coordinates = [(f, r, m) for f in (0, 1) for r in range(2) for m in (*q, *p)]
    decks = {(f, w): tuple(coordinates.index((f, r, m)) for r in range((w+1)//2) for m in (*q[:w], *p))
             for f, w in set(keys)}
    demands = [frozenset(decks[shape]) for shape in keys]

    @cache
    def best(g, held):
        if g == len(keys):
            return 0
        d = demands[g]
        available = held | d
        return len(d-held) + min(best(g+1, frozenset(exit))
                                 for size in range(min(persistent, len(available))+1)
                                 for exit in combinations(available, size))

    # Independent factor coordinates retain their own digits and prime.
    raw = [[[[(1-2*((f+r+c+i) % 2)) * (17*f+29*(r+1)+37*(c+1)+5*i*i) for i in range(n)]
             for c in range(2)] for r in range(2)] for f in (0, 1)]
    digits = [[[(1-2*((g+r+i) % 2)) * (21*g+41*r+7*i*i+13) for i in range(n)]
               for r in range((w+1)//2)] for g, (_, w) in enumerate(keys)]
    roots = {}
    for m in (*q, *p):
        psi = next(x for x in range(2, m) if pow(x, n, m) == m-1)
        roots[m] = [pow(psi, 2*i+1, m) for i in range(n)]

    def encode(words, m):
        return [sum(v*pow(x, i, m) for i, v in enumerate(words)) % m for x in roots[m]]

    def decode(words, m):
        return [sum(v*pow(x, -i, m) for v, x in zip(words, roots[m], strict=True)) * pow(n, -1, m) % m
                for i in range(n)]

    packed = [[encode(row, m) for row in raw[f][r]] for f, r, m in coordinates]
    actual = [{m: [[0]*n for _ in range(2)] for m in (*q[:w], *p)} for _, w in keys]
    order = [[] for _ in keys]

    def consume(g, page):
        order[g].append(page)
        _, r, m = coordinates[page]
        operand = encode(digits[g][r], m)
        for c in range(2):
            actual[g][m][c] = [(x+y*z) % m for x, y, z in zip(actual[g][m][c], packed[page][c], operand, strict=True)]

    observed = replay_slot_policy(keys, decks, len(coordinates), persistent, batch, consume)
    optimum = best(0, frozenset())
    require(observed["misses"] == optimum and observed["peak_live_slots"] == persistent+batch and observed["persistent_evictions"] > 0,
            "tiny outcome differs from exact interval capacity or misses eviction and re-promotion")
    require(any(steps != list(decks[shape]) for steps, shape in zip(order, keys, strict=True)) and
            all(sorted(steps) == sorted(decks[shape]) for steps, shape in zip(order, keys, strict=True)),
            "tiny fixture missed a true permutation or changed a term")
    accumulator_count = lowered_count = 0
    divisor = prod(p)
    crt = [divisor//m*pow(divisor//m, -1, m) for m in p]
    for g, (f, w) in enumerate(keys):
        acc = {m: [decode(values, m) for values in parts] for m, parts in actual[g].items()}
        for c in range(2):
            terms = [b338.toy_negacyclic(d, raw[f][r][c]) for r, d in enumerate(digits[g])]
            ref = [sum(col) for col in zip(*terms, strict=True)]
            for m in (*q[:w], *p):
                require(acc[m][c] == [x % m for x in ref], "reordered integral accumulator differs")
                accumulator_count += n
            rho = [center(sum(weight*acc[m][c][i] for weight, m in zip(crt, p, strict=True)), divisor) for i in range(n)]
            for m in q[:w]:
                low = [(x-y)*pow(divisor, -1, m) % m for x, y in zip(acc[m][c], rho, strict=True)]
                require(low == [((x-center(x, divisor))//divisor) % m for x in ref], "final exact P lowering differs")
                lowered_count += n
    return {"key_family_and_active_q_limbs": keys, "primes_q": q, "primes_p": p, "persistent_slots": persistent, "batch_slots": batch,
            "exhaustive_minimum_misses": optimum, "q_p_accumulator_words": accumulator_count, "exact_lowered_words": lowered_count,
            "resident_first_pages_by_gadget": order, "outcome": observed}


def replay():
    return {"schema": "mollu/batch-344/prune-reserved-batch/v1", "spec_sha256": file_sha256(SPEC),
            "fixed_capacity": {"persistent_slots": PERSISTENT, "batch_slots": BATCH, "full_slabs": PERSISTENT+BATCH,
                               "total_key_slot_allocation_bytes": (PERSISTENT+BATCH)*SLAB},
            "bound_receipts": {"B340": b343.B340_SHA, "B343": B343_SHA},
            "fixed_trace_model": traced(), "independent_tiny": tiny(), "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    result = json.dumps(replay(), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(result == ARCHIVE.read_text(), "B344 exact replay differs")
        print(f"Verified {ARCHIVE.relative_to(ROOT)}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
