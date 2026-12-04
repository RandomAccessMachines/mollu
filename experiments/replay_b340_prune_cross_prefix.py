"""Source-bound, fixed-order replay of same-key slabs across Q prefixes."""

import argparse
from array import array
from gzip import decompress
from hashlib import sha256
from heapq import heapify, heappop, heappush
import json
from math import prod
import os
from pathlib import Path
import subprocess

from experiments import replay_b337_prune_key_cache as b337
from experiments import replay_b338_prune_key_slabs as b338
from experiments import replay_prune_session_trace as b182
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b266_bgv_row_pair import center


ROOT = b338.ROOT
SPEC = ROOT / "research/batches/340-prune-cross-prefix-spec.md"
ARCHIVE = ROOT / "benchmarks/batch-340-prune-cross-prefix.json"
B338_SHA = "decc8970e7184f52e27329536683a9b263a525edcb5b322a8219d24f23a236f0"
SOURCE_PROJECTION_SHA = "33c5e0ee62806764b159b111c2db30e7e561cd25e08e777363986715e4e56c37"
PRUNE_FILES = {
    "backends/rnsckks/keys.go": b338.KEY_SHA,
    "backends/rnsckks/engine.go": "a3ac69c29163d22a5e3d1cfe0ac5b690f6a83dbfb2c9eca3abc845e9e1558c6f",
    "backends/rnsckks/device.go": "90b1bd2539795048188bb8ade1c4b4478b7825ad44e6d846c8985b9c3eee008c",
    "backends/rnsckks/bootstrap.go": "cbe42a2fade0bc31d8bab28e3064c020f37f45849a30eaf2a3e3127a5eed81e1",
    "backends/rnsckks/bootstrap_schedule.go": "00ce03896edbf17f2f08bc35d1ab814fabc297d115ef1b7643e2f2bf1ca9509a",
    "models/calibration/session_resource_schedule.go": "93c2f4ea6e4172a17a239b237d55d663e788ec8ca6456b4e93bf6b07029478ad",
    "models/calibration/session_contract.go": "3edce88693d760d47f62597e13fbc1040a2a05c82d4ffd8715a37ca1fb4a1d57",
    "models/calibration/session_resident.go": "d0cb53bb28333e28cb2bd1a6040da5708ca1f8db2d15fb8ceeab54fc948cd46e",
    "backends/lattigo/bootstrap.go": "f04a42bf0d156706446cabb145f6ec5cfbd11452d5f246070d2be68367352ac9",
    "backends/execute/resident.go": "1bd1d62680b00c719e07d62c5dd5580d12fa76297f8be8056fe5ef91f653ed88",
    "go.mod": "89c9817ef4bd3be73a9765ed6d06412631f7851ec4812ca04e775de1460fec4b",
}
LATTIGO_FILES = {
    "core/rlwe/keys.go": "ec7eb408931b3d08f924dcd0377ee695b3de2923ede30fbf3057e5c1688d1f72",
    "core/rlwe/keygenerator.go": "1d92fecc2797d9db3ac6000eec8275025e606847838408cc308bcb86a73d272c",
    "circuits/ckks/bootstrapping/keys.go": "eddf0a93592f7ac43cb535e920ebfd024bab9122b1201e1ec6f83c51bf049d62",
}


def bound_source(checkout):
    git = ["git", "-C", str(checkout), "show"]
    env = {**os.environ, "GIT_OPTIONAL_LOCKS": "0"}
    for name, expected in {**PRUNE_FILES, b337.PLAN: b182.PLAN_SHA}.items():
        blob = subprocess.check_output([*git, f"{b337.PIN}:{name}"], env=env)
        require(sha256(blob).hexdigest() == expected, f"unexpected pinned Prune source: {name}")
    plan = strict_json(blob)
    profile = plan["security_exposure"]["working_bootstrap"]
    params = profile["Parameters"]
    require(params["RingDimension"] == b182.N and profile["EphemeralSecretWeight"] == 0
            and len(plan["phases"]) == 5 and len(params["P"]) == b182.P
            and max(params["Q"] + params["P"]) >= 1 << 31, "incompatible phase, encapsulation or width")
    basis = [params["Q"], params["P"]]
    entries = plan["evaluation_keys"]
    families = {}
    for record in entries:
        if record["basis"] == "working":
            gal = record.get("galois_element", 0)
            require(record["kind"] == ("bootstrap-galois" if gal else "bootstrap-relinearization")
                    and record["source_p_level"] + 1 == len(params["P"])
                    and record["source_q_level"] + 1 == len(params["Q"]) and gal not in families,
                    "ambiguous working source family")
            families[gal] = [record["kind"], record["source_q_level"] + 1]
    # The resident constructor adds a working-basis key for missing rotation
    # elements only. It never loads the separate ciphertext's residual key.
    for record in entries:
        if record["basis"] == "residual" and record["kind"] == "rotation":
            gal = record["galois_element"]
            require(gal == pow(5, record["rotation"], 2*b182.N), "residual rotation map changed")
            families.setdefault(gal, ["resident-extra-working-rotation", record["source_q_level"] + 1])
    cap_bytes = sum(b182.payload(q) for _, q in families.values())
    require(cap_bytes == plan["resources"]["native_working_key_union_source_coefficient_bytes"],
            "maximum supplied caps differ from the public working key union")
    return {"basis": basis, "families": {str(k): v for k, v in sorted(families.items())}, "source_union_bytes": cap_bytes,
            "phase_names": [r["name"] for r in plan["phases"]]}


def decks_for(keys, basis, families, cross_prefix):
    q, p = basis
    pages, decks = {}, {}
    for gal, active in sorted(set(keys)):
        family, cap = families[str(gal)]
        require(gal != 1 and active <= cap, "ambiguous switch or demand exceeds the supplied key cap")
        sides = [("Q", m) for m in q[:active]] + [("P", m) for m in p]
        geometry = ((active + len(p) - 1) // len(p), len(sides))
        identifiers = []
        for row in range(geometry[0]):
            for side, modulus in sides:
                identity = (family, gal, row, side, modulus)
                if not cross_prefix:
                    identity += (active,)
                identifiers.append(pages.setdefault(identity, len(pages)))
        require(len(set(identifiers)) == len(identifiers) == b338.slab_count(active), "changed fixed slab deck")
        decks[gal, active] = tuple(identifiers)
    return decks, len(pages)


def replay_cache(keys, decks, count, cap):
    stream = array("I", (page for shape in keys for page in decks[shape]))
    end = len(stream)
    next_uses = array("I", [end]) * end
    future = [end] * count
    for i in range(end-1, -1, -1):
        p = stream[i]
        next_uses[i], future[p] = future[p], i
    resident, priority = {}, []
    i = hit = miss = eject = peak = huge_miss = huge_count = 0
    for shape in keys:
        pages = decks[shape]
        huge = len(pages) > cap
        huge_count += huge
        for p in pages:
            if p in resident:
                hit += 1
            else:
                miss += 1
                huge_miss += huge
                if len(resident) == cap:
                    while True:
                        _, old, victim = heappop(priority)
                        if resident.get(victim, (None, None))[1] == old:
                            del resident[victim]
                            eject += 1
                            break
            rank = (-next_uses[i], i)
            resident[p] = rank
            heappush(priority, (*rank, p))
            if len(priority) > 4*cap:
                priority = [(*r, k) for k, r in resident.items()]
                heapify(priority)
            peak = max(peak, len(resident))
            i += 1
    slab = b338.SLAB
    require(i == hit+miss == end and eject+len(resident) == miss and peak <= cap, "resident slab count or order differs")
    return {"requests": len(keys), "slab_occurrences": end, "hits": hit, "misses": miss, "evictions": eject,
            "upload_bytes": slab*miss, "cold_every_occurrence_bytes": slab*end,
            "peak_live_key_bytes_including_active": slab*peak, "resident_bytes_at_end": slab*len(resident),
            "whole_key_oversize_requests": huge_count, "uploads_on_those_same_requests": slab*huge_miss}


def replay_traces(source):
    encoded = json.dumps(source, sort_keys=True, separators=(",", ":")).encode()
    require(sha256(encoded).hexdigest() == SOURCE_PROJECTION_SHA, "the projected source-family manifest changed")
    require(file_sha256(b338.ARCHIVE) == B338_SHA and file_sha256(b337.ARCHIVE) == b338.B337_HASH,
            "prior model receipts changed")
    b338_data = strict_json(b338.ARCHIVE.read_bytes())
    b337_data = strict_json(b337.ARCHIVE.read_bytes())
    raw = decompress(b337.TRACE.read_bytes())
    require(sha256(raw).hexdigest() == b337_data["uncompressed_trace_sha256"], "B182 trace changed")
    traces = strict_json(raw)
    basis, families = source["basis"], source["families"]
    require(basis == b338_data["working_basis"] and b338.digest(basis) == b338.BASIS_SHA,
            "trace basis is incompatible with the retained source")
    outcomes = {}
    for label in b182.LABELS:
        keys = b182.cache_keys(traces[label])
        distinct, separate = decks_for(keys, basis, families, False)
        shared, alias_count = decks_for(keys, basis, families, True)
        old = replay_cache(keys, distinct, separate, b338.BUDGET//b338.SLAB)
        new = replay_cache(keys, shared, alias_count, b338.BUDGET//b338.SLAB)
        require(old == b338_data["public_trace_results"][label]["slab_stream_active_next_use"],
                "independent active-shape replay differs from B338")
        whole = b337_data["models"][label][str(b338.BUDGET)][b337.ACTIVE_NEXT]["counters"]["UploadBytes"]
        require(new["slab_occurrences"] == old["slab_occurrences"] and new["misses"] <= old["misses"],
                "cross-prefix quotient changed the fixed demands or raised optimal page misses")
        outcomes[label] = {"b337_whole_key_bytes": whole, "b338_separate_shape_bytes": old["upload_bytes"],
                           "new_replay": new, "saved_from_b338_bytes": old["upload_bytes"] - new["upload_bytes"],
                           "saved_from_b337_bytes": whole - new["upload_bytes"], "distinct_slab_identities": alias_count,
                           "b338_distinct_slab_identities": separate, "all_requests_have_a_source": True,
                           "used_families": len({gal for gal, _ in keys}),
                           "families_with_cross_prefix_demands": sum(len({q for g, q in distinct if g == gal}) > 1
                                                                    for gal in {g for g, _ in distinct})}
    stock = outcomes[b182.STOCK]
    passed = (20 * stock["new_replay"]["upload_bytes"] <= 19 * stock["b337_whole_key_bytes"] and
              all(row["saved_from_b337_bytes"] >= 0 for row in outcomes.values()))
    return {"stock_bound_twenty_times_upload": 19 * stock["b337_whole_key_bytes"], "primary_gate": passed,
            "traces": outcomes}


def toy_prefixes():
    n, q, p = 8, (97, 113, 193, 257), (241, 337)
    special = len(p)
    coefficients = [(-1)**j * (101823 + 43294*j) for j in range(n)]
    key = [[[(-1)**(r+c+i)*(17493*(r+1)*(c+3)+9587*i*i+23*i) for i in range(n)]
            for c in range(2)] for r in range(2)]

    roots = {}
    for modulus in (*q, *p):
        psi = next(x for x in range(2, modulus) if pow(x, n, modulus) == modulus-1)
        roots[modulus] = [pow(psi, 2*j+1, modulus) for j in range(n)]

    def evaluate(poly, modulus):
        return [sum(a*pow(x, i, modulus) for i, a in enumerate(poly)) % modulus for x in roots[modulus]]

    def inverse(values, modulus):
        return [sum(a*pow(x, -j, modulus) for a, x in zip(values, roots[modulus], strict=True))
                * pow(n, -1, modulus) % modulus for j in range(n)]

    mont = 1 << 64
    source = {(r, c, m): [x*mont % m + m*(i % 3) for i, x in enumerate(evaluate(poly, m))]
              for r, row in enumerate(key) for c, poly in enumerate(row) for m in (*q, *p)}

    def pack(width):
        rows = (width + special - 1) // special
        return [x % modulus for c in range(2) for r in range(rows) for modulus in (*q[:width], *p)
                for x in source[r, c, modulus]]

    def address(width, c, row, m):
        rows = (width + special - 1) // special
        limb = q.index(m) if m in q else width + p.index(m)
        return n*((c*rows+row)*(width+special)+limb)

    high = pack(len(q))
    records, digit_words = {}, {}
    for width in (2, 3, 4):
        moduli = (*q[:width], *p)
        fresh = pack(width)
        digits = [[center(x, prod(q[start:min(start+special, width)])) for x in coefficients]
                  for start in range(0, width, special)]
        digit_words[width] = digits
        acc = {m: [[0]*n for _ in range(2)] for m in moduli}
        ref = [[0]*n for _ in range(2)]
        checked, wrong_address = 0, None
        for r, digit in enumerate(digits):
            for c in range(2):
                ref[c] = [x+y for x, y in zip(ref[c], b338.toy_negacyclic(digit, key[r][c]), strict=True)]
                for m in moduli:
                    low_offset = address(width, c, r, m)
                    high_offset = address(len(q), c, r, m)
                    retained = high[high_offset:high_offset+n]
                    require(retained == fresh[low_offset:low_offset+n] == [x % m for x in source[r, c, m]],
                            "cross-prefix matching words differ")
                    checked += n
                    # Applying the smaller view's offset to the larger component-major
                    # storage silently accesses a different modulus or digit row.
                    literal_offset = high[low_offset:low_offset+n]
                    if m in p and wrong_address is None and literal_offset != retained:
                        wrong_address = {"row": r, "component": c, "p_modulus": m,
                                         "low_pack_word_offset": low_offset, "high_pack_word_offset": high_offset,
                                         "first_word_correct": retained[0], "first_word_wrong_source": literal_offset[0]}
                    inv_mont = pow(mont, -1, m)
                    acc[m][c] = [(x+y*z*inv_mont) % m for x, y, z in
                                 zip(acc[m][c], evaluate(digit, m), retained, strict=True)]
        product_words = {m: [inverse(x, m) for x in acc[m]] for m in moduli}
        require(all(product_words[m] == [[x % m for x in part] for part in ref] for m in moduli),
                "retained slab accumulator differs from the integer negacyclic reference")
        divisor = prod(p)
        crt = [divisor//m * pow(divisor//m, -1, m) for m in p]
        lowering_checks = 0
        for c in range(2):
            remainders = [center(sum(product_words[m][c][i]*v for m, v in zip(p, crt, strict=True)), divisor)
                          for i in range(n)]
            for m in q[:width]:
                result = [(x-y)*pow(divisor, -1, m) % m for x, y in zip(product_words[m][c], remainders, strict=True)]
                expected = [((x-center(x, divisor))//divisor) % m for x in ref[c]]
                require(result == expected, "centered P quotient differs after complete accumulation")
                lowering_checks += n
        records[str(width)] = {"matching_packed_words": checked, "accumulator_words": len(moduli)*2*n,
                               "exact_lowering_words": lowering_checks, "wrong_p_address": wrong_address,
                               "qp_accumulator_digest": b338.digest([product_words[m] for m in moduli])}
    require(digit_words[3][1] != digit_words[4][1] and records["3"]["wrong_p_address"] is not None,
            "missing partial-last-row or wrong-P-position witness")
    return {"degree": n, "q": q, "p": p, "different_partial_row_first_input_digit": [digit_words[w][1][0] for w in (3, 4)],
            "prefixes": records}


def replay(source):
    return {"schema": "mollu/batch-340/prune-cross-prefix/v1", "spec_sha256": file_sha256(SPEC),
            "prune_revision": b337.PIN, "prune_public_plan_sha256": b182.PLAN_SHA,
            "source_projection_sha256": SOURCE_PROJECTION_SHA, "binding": source,
            "source_files_sha256": PRUNE_FILES, "lattigo_v6_2_0_source_files_sha256": LATTIGO_FILES,
            "source_projection_contains_realized_key_bytes": False, "b338_receipt_sha256": B338_SHA,
            "capacity": {"slab_bytes": b338.SLAB, "total_bytes_including_active": b338.BUDGET},
            "fixed_order_cache": replay_traces(source), "exact_toy": toy_prefixes(), "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prune-checkout", type=Path)
    parser.add_argument("--lattigo-source", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    require(args.prune_checkout is not None or args.verify, "fresh evaluation needs the pinned Prune source")
    if args.lattigo_source:
        for name, expected in LATTIGO_FILES.items():
            require(file_sha256(args.lattigo_source / name) == expected, f"unexpected Lattigo source: {name}")
    source = bound_source(args.prune_checkout) if args.prune_checkout else strict_json(ARCHIVE.read_bytes())["binding"]
    result = json.dumps(replay(source), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(result == ARCHIVE.read_text(), "B340 exact replay differs")
        print(f"Verified {ARCHIVE.relative_to(ROOT)}")
    else:
        print(result, end="")


if __name__ == "__main__":
    main()
