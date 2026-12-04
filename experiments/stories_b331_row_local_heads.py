"""Compare literal and centered coefficient phases for row-local BGV heads."""

import argparse
import json
from pathlib import Path

from experiments import stories_b266_bgv_row_pair as b266
from experiments import stories_b326_cross_energy_phase as b326
from experiments import stories_b327_shared_difference as b327
from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.stories_b248_quadratic_prepared import product_exact


ROOT = b266.ROOT
SPEC = ROOT / "research/batches/331-row-local-heads-spec.md"
RESULT = ROOT / "benchmarks/batch-331-row-local-heads.json"
B328 = ROOT / "benchmarks/batch-328-owner-aligned-factor.json"
B330 = ROOT / "benchmarks/batch-330-native-tensor.json"
B328_SHA = "cadd31f5d5ed1a1b499ae955f279b9fef027e7a1c095163f7a19a7f5ee905c96"
B330_SHA = "9f7283b9a46265da6d83ed8f9b4826dbfa39a2db99b09110e46d421072313e5a"
N, T = 8192, 8899605430273
Q0, Q1, P = 17592185438209, 144115188075134977, 65537
Q = Q0 * Q1
HALF = N // 2
ROLES = ("U", "V", "B")
LAYOUTS = {"replicated_queries": (32, (2048, None)), "row_local_queries": (16, (1024, 2048))}


def layout_sites(width):
    result = []
    for lane in range(N):
        row, col = divmod(lane, HALF)
        panel, within = divmod(col, width * 64)
        feature, query = divmod(within, width)
        if width == 16:
            query += 16 * row
            heads = panel, panel + 4
        else:
            first = 4 * row + panel
            heads = first, first + 2
        result.append((query, feature, heads))
    require(sorted((q, f, h) for q, f, heads in result for h in heads) ==
            [(q, f, h) for q in range(32) for f in range(64) for h in range(8)],
            "layout does not cover each query, feature and head exactly once")
    return result


def add(a, b):
    return [x + y for x, y in zip(a, b, strict=True)]


def element(shift):
    return 2 * N - 1 if shift is None else pow(5, shift, 2 * N)


def signed_tensor(a, b):
    output = product_exact(a, b, [0] * N)
    for k in (0, 1, N // 2, N - 1):
        require(output[k] == sum((1 if j <= k else -1) * x * b[(k - j) % N] for j, x in enumerate(a)),
                "signed coefficient convolution disagrees at checked index")
    return output


def check_stage(history, label, poly, expected, modulus, decoder, read, **metadata):
    require(all(decoder * x % T == y % T for x, y in zip(read(poly), expected, strict=True)),
            f"{label}: unwrapped signed coefficients disagree with independent clear slots")
    state, decoded = b326.stage(poly, modulus, decoder, expected, T, read)
    history.append({"stage": label, "word_modulus": modulus, "scale_mod_t": pow(decoder, -1, T), **metadata, **state})
    return decoded


def fold_stage(history, label, poly, words, shifts, modulus, decoder, read):
    for step in shifts:
        rotation = element(step)
        if step is None:
            sources = ((lane + HALF) % N for lane in range(N))
        else:
            sources = ((lane // HALF) * HALF + (lane + step) % HALF for lane in range(N))
        words = add(words, [words[i] for i in sources])
        poly = b266.fold(poly, rotation)
        check_stage(history, f"{label}/{step if step is not None else 'row_exchange'}", poly, words,
                    modulus, decoder, read, galois_element=rotation)
    return poly, words


def producer(role, data, differences, site, head_shifts, expected, put, read):
    history, terms, local = [], [], []
    for j in range(2):
        gains = [data[q][0][heads[j]] for q, _, heads in site]
        d = differences[j]
        a, b = put(gains), put(d)
        check_stage(history, f"gain/{j}", a, gains, Q, 1, read)
        values = [g * x for g, x in zip(gains, d, strict=True)]
        term = signed_tensor(a, b)
        check_stage(history, f"first_tensor/{j}", term, values, Q, 1, read, degree=2)
        terms.append(term)
        local.append(values)
    poly, words = add(*terms), add(*local)
    check_stage(history, "sum_relinearized_zero_mask", poly, words, Q, 1, read, degree=1)
    poly, words = fold_stage(history, "head_fold", poly, words, head_shifts, Q, 1, read)
    offsets = [data[q][2][f] for q, f, _ in site]
    offset = put(offsets)
    check_stage(history, "offset", offset, offsets, Q, 1, read)
    final = [expected[q][f] for q, f, _ in site]
    require(add(words, offsets) == final, f"{role}: the complete head schedule misses a term")
    poly = add(poly, offset)
    check_stage(history, "residual", poly, final, Q, 1, read)
    return poly, history


def first_failure(history):
    return next((step["stage"] for step in history if step["wrong_physical_slots"]), None)


def cross_orders(producers, site, words, energies, width, read):
    local = [words["V"][q][f] * words["B"][q][f] for q, f, _ in site]
    expected = [energies[q] for q, _, _ in site]
    tensor = signed_tensor(producers["V"], producers["B"])
    tensor_history = []
    check_stage(tensor_history, "cross_tensor", tensor, local, Q, 1, read, degree=2)
    check_stage(tensor_history, "cross_relinearized_zero_mask", tensor, local, Q, 1, read, degree=1)
    schedules = {}
    for high_fold in (False, True):
        history = list(tensor_history)
        coeffs, target = tensor, local
        if not high_fold:
            coeffs, rounding = b326.dropped(coeffs, T, Q0, Q1)
            check_stage(history, "drop", coeffs, target, Q0, Q1, read, rounding=rounding)
        q, decoder = (Q, 1) if high_fold else (Q0, Q1)
        coeffs, final = fold_stage(history, "feature_fold", coeffs, target, (width << j for j in range(6)),
                                   q, decoder, read)
        require(final == expected, "feature schedule changes the per-query F40 sums")
        if high_fold:
            coeffs, rounding = b326.dropped(coeffs, T, Q0, Q1)
            check_stage(history, "drop", coeffs, expected, Q0, Q1, read, rounding=rounding)
        actual, decoded = b326.stage(coeffs, Q0, Q1, expected, T, read)
        anchor = min(energies)
        misses = sum(anchor + (x - anchor) % T != y for x, y in zip(decoded, expected, strict=True))
        require(max(energies) < anchor + T and misses == actual["wrong_physical_slots"],
                "the field chart does not recover the anchored integers")
        name = "fold_then_drop" if high_fold else "drop_then_fold"
        schedules[name] = {"stages": history, "first_wrong": first_failure(history), "wrong_final_slots": misses}
    return schedules, tensor


def price(factors, width, head_shifts):
    q0_bits, q1_bits, p_bits = (x.bit_length() for x in (Q0, Q1, P))
    families = [set(), set(), set()]
    for rows in factors.values():
        for h in range(8):
            families[0].add(tuple(g[h] for g, _, _ in rows))
            families[1].add(tuple(f[h] for _, ds, _ in rows for f in ds))
        families[2].add(tuple(o for _, _, os in rows for o in os))
    g, d, o = map(len, families)
    raw_slots = 32 * g + 2048 * (d + o)
    frames = {"raw_grant": (raw_slots + N - 1) // N, "full_panel": 2 + 3 * 3}
    bins = {}
    for name, requests in frames.items():
        high = requests + 1
        bins[name] = {"q1_request_frames": requests,
                      "tight_recurrent_coefficient_bytes": N * (high * (q0_bits + q1_bits) + q0_bits) // 4,
                      "native_recurrent_coefficient_bytes": N * 16 * (2 * high + 1)}
    plans = {}
    for fold_level in (0, 1):
        bank = {("relinearization", 0): [(1, "sum of head tensors for U/V/B"), (1, "cross tensor")]}
        for shift in head_shifts:
            bank.setdefault(("galois", element(shift)), []).append((1, f"head_fold/{shift}"))
        for j in range(6):
            shift = width << j
            bank.setdefault(("galois", element(shift)), []).append((fold_level, f"feature_fold/{shift}"))
        keys = [{"kind": k, "galois_element": g if k == "galois" else None,
                 "max_q_level": max(level for level, _ in users), "consumers": users}
                for (k, g), users in bank.items()]
        high = sum(k["max_q_level"] == 1 for k in keys)
        low = len(keys) - high
        plans[str(fold_level)] = {"material_union": keys, "high_low_counts": [high, low],
                                  "native_seeded_key_coefficient_bytes": N * 8 * (6 * high + 2 * low),
                                  "tight_seeded_key_coefficient_bytes": b266.key_words(
                                      N, high, low, q0_bits + q1_bits, q0_bits, p_bits)}
    return {"codec_frames": bins, "raw_operand_slots": raw_slots, "gain_difference_offset_families": [g, d, o],
            "equal_grant_ckks_tight_recurrent_coefficient_bytes": 997376,
            "rotation_uses": {"head_per_producer": 2, "feature": 6, "total": 12}, "key_plans": plans}


def run_layout(width, head_shifts, factors, words, energies, put, read):
    sites = layout_sites(width)
    differences = [[factors["U"][q][1][f][heads[j]] for q, f, heads in sites] for j in range(2)]
    inputs = []
    for j, d in enumerate(differences):
        check_stage(inputs, f"difference/{j}", put(d), d, Q, 1, read)
    built = {role: producer(role, factors[role], differences, sites, head_shifts, words[role], put, read) for role in ROLES}
    raw = {role: c for role, (c, _) in built.items()}
    centered = {role: [b266.center(x, T) for x in c] for role, c in raw.items()}
    carries, clean = {}, []
    for role in ROLES:
        physical = [words[role][q][f] for q, f, _ in sites]
        clean_coeffs = put(physical)
        require(clean_coeffs == centered[role], "centered producer differs from independent encoding")
        check_stage(clean, role, clean_coeffs, physical, Q, 1, read)
        delta = [(x - y) // T for x, y in zip(raw[role], clean_coeffs, strict=True)]
        require(all(x == y + T*d for x, y, d in zip(raw[role], clean_coeffs, delta, strict=True)), "producer carries")
        carries[role] = {"nonzero_coefficients": sum(d != 0 for d in delta), "peak_absolute_multiple": max(map(abs, delta))}
    literal, literal_tensor = cross_orders(raw, sites, words, energies, width, read)
    canonical, canonical_tensor = cross_orders(centered, sites, words, energies, width, read)
    require(all((x - y) % T == 0 for x, y in zip(literal_tensor, canonical_tensor, strict=True)), "same cross field words")
    return {"queries_per_row": width, "input_stages": inputs, "producers": {role: h for role, (_, h) in built.items()},
            "producer_first_wrong": {role: first_failure(h) for role, (_, h) in built.items()},
            "centered_producer_grant_checks": clean, "producer_carries_removed_by_grant": carries,
            "literal_producer_orders": literal, "centered_producer_orders": canonical,
            "cost_forecast": price(factors, width, head_shifts)}


def prior_summaries(paths):
    require([file_sha256(p) for p in paths] == [B328_SHA, B330_SHA], "exact B328/B330 receipt pins changed")
    b328, b330 = [strict_json(p.read_bytes()) for p in paths]
    old = b328["rows"]["F4/F13/8192/combined"]
    require(old["basis_tqp"] == [T, Q0, Q1, P] and b330["n"] == N and b330["t"] == T and b330["q"] == [Q0, Q1]
            and b330["p"] == [P], "comparison basis differs")
    return {"b328_combined_old_layout": {mode: {"high_local_wrong": info["high_tensor"]["wrong_physical_slots"],
                                               "complete_schedules": info["complete_schedules"]}
                                         for mode, info in old["phase"].items()},
            "b330_native_draws": [{a["name"]: a["first_wrong_common_stage"] for a in draw["arms"]}
                                  for draw in b330["draws"]]}


def replay(paths):
    require(len({T, Q0, Q1, P}) == 4 and all(b326.prime64(x) and x % (2 * N) == 1 for x in (T, Q0, Q1, P)),
            "invalid exact basis")
    rows = b266.fixture()
    u, v = [list(b266.quantized(rows, *qt, False, False, False)) for qt in ((11, 13), (4, 13))]
    b = []
    for (g, ds, off), (h, ds2, off2) in zip(u, v, strict=True):
        require(ds == ds2, "independent coarse and fine difference words differ")
        b.append(([x - 64*y for x, y in zip(g, h, strict=True)], ds,
                  [x - 64*y for x, y in zip(off, off2, strict=True)]))
    factors = dict(zip(ROLES, (u, v, b), strict=True))
    words = {k: b326.residual(f) for k, f in factors.items()}
    require(words["B"] == [[x - 64*y for x, y in zip(a, b, strict=True)] for a, b in zip(words["U"], words["V"], strict=True)],
            "combined producer changes the clear right factor")
    energies, _, numerical = b327.cross_continuation(rows, u, v)
    release = [b327.report(b327.scores(w, r[4], 1 << (b266.BITS - 24)), w)
               for r, w in zip(rows, words["U"], strict=True)]
    require(all(x["passes"] for r in release for x in r.values()), "the changed F24 release fails physical gates")
    put, read = b326.ring_context(N, T)
    prior = prior_summaries(paths)
    layouts = {name: run_layout(width, shifts, factors, words, energies, put, read)
               for name, (width, shifts) in LAYOUTS.items()}
    old = layouts["replicated_queries"]
    for mode in ("canonical_producers", "literal_producers"):
        orders = old["centered_producer_orders" if mode.startswith("canonical") else "literal_producer_orders"]
        archived = prior["b328_combined_old_layout"][mode]
        require(orders["drop_then_fold"]["stages"][0]["wrong_physical_slots"] == archived["high_local_wrong"] and
                [k for k, v in orders.items() if v["first_wrong"] is None] == archived["complete_schedules"],
                "same-layout clean comparison changed relative to B328")
    return {"schema": "mollu/batch-331/row-local-heads/v1", "spec_sha256": file_sha256(SPEC),
            "reference_receipt_sha256": {"B328": B328_SHA, "B330": B330_SHA},
            "n": N, "t": T, "q": [Q0, Q1], "p": [P], "release_fraction_bits": 24, "energy_fraction_bits": 40,
            "changed_release_and_clear_successor": {"release_rows": release, "successor": numerical},
            "prior_observations": prior, "layouts": layouts, "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--b328", type=Path, default=B328)
    parser.add_argument("--b330", type=Path, default=B330)
    args = parser.parse_args()
    raw = json.dumps(replay((args.b328, args.b330)), indent=2, sort_keys=True, allow_nan=False) + "\n"
    if args.verify:
        require(raw == RESULT.read_text(), "B331 exact replay differs")
        print(f"Verified {RESULT.relative_to(ROOT)}")
    else:
        print(raw, end="")


if __name__ == "__main__":
    main()
