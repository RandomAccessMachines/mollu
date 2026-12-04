"""Price frozen dual-quantizer routes with explicit packing and bank grants."""

import argparse
from functools import cache
from itertools import product
import json
from math import gcd, isqrt, prod
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b266_bgv_row_pair import (
    B263, ROOT, ckks_wire, fixture, prime_at, quantized,
)
from experiments.stories_b323_anchored_energy import incumbent_b265


SPEC = ROOT / "research/batches/324-dual-quantizer-price-spec.md"
RECEIPT = ROOT / "benchmarks/batch-324-dual-quantizer-price.json"
PRECISION = ROOT / "benchmarks/batch-324-dual-precision.json"
ROLES = ("release", "numerator", "energy")
KINDS = ("gain", "difference", "offset")
DEGREES = (4096, 8192)
QUERIES, FEATURES, HEADS = 32, 64, 8
PANEL = QUERIES * FEATURES
FIXED_RELEASE = (10, 12)
CONTROL = {
    "B266_shared_F22": ((10, 12), (10, 12), (10, 12)),
    "B323_F24_numerator_shared_energy": ((10, 12), (11, 13), (11, 13)),
    "F24_numerator_reusing_F22_energy": ((10, 12), (11, 13), (10, 12)),
}
PARTITIONS = (
    ((0,), (1, 2)),
    ((1,), (0, 2)),
    ((2,), (0, 1)),
    ((0,), (1,), (2,)),
)
ORDINARY_SCREEN_BITS = {4096: 106, 8192: 214}


def ceil_div(x, y):
    return (x + y - 1) // y


@cache
def rows():
    return fixture()


def normalized_panel(values, scale):
    return tuple(x << (26 - scale) for x in values)


@cache
def quantized_route(q):
    fg, fd = q
    batches = tuple(quantized(rows(), fg, fd, False, False, False))
    gains = [normalized_panel((g[h] for g, _, _ in batches), fg) for h in range(HEADS)]
    differences = [normalized_panel((row[h] for _, ds, _ in batches for row in ds), fd)
                   for h in range(HEADS)]
    offset = normalized_panel((o for _, _, offsets in batches for o in offsets), fg + fd)
    residuals = tuple(tuple(sum(g * v for g, v in zip(gs, row, strict=True)) + o
                            for row, o in zip(ds, offsets, strict=True))
                      for gs, ds, offsets in batches)
    energies = tuple(sum(x * x for x in row) for row in residuals)
    span = max(energies) - min(energies)
    divisor = gcd(*(x - energies[0] for x in energies)) or 1
    return {"panels": (gains, differences, [offset]), "products": tuple(zip(gains, differences, strict=True)),
            "signed_codes": 1 + 2 * max(abs(x) for row in residuals for x in row),
            "energy_span_codes": span + 1, "energy_quotient_codes": span // divisor + 1,
            "energy_divisor": divisor}


@cache
def group_data(route_q, group):
    states = [quantized_route(route_q[j]) for j in group]
    panels = [len(set(p for state in states for p in state["panels"][j])) for j in range(3)]
    products = len(set(p for state in states for p in state["products"]))
    residual_codes = max((s["signed_codes"] for j, s in zip(group, states, strict=True) if j != 2), default=1)
    energy = quantized_route(route_q[2]) if 2 in group else None
    interval = energy["energy_span_codes"] if energy else 1
    quotient = energy["energy_quotient_codes"] if energy else 1
    return {"panels": panels, "distinct_head_products": products,
            "raw_scalar_slots": QUERIES * panels[0] + PANEL * (panels[1] + panels[2]),
            "public_gain_slots": PANEL * (panels[1] + panels[2]),
            "interval_codes": max(residual_codes, interval), "quotient_codes": max(residual_codes, quotient),
            "energy_divisor": energy["energy_divisor"] if energy else 1}


def first_tensor_floor(n, t):
    return 1 + 2 * (isqrt(78 * t**4 * n * 16**2 - 1) + 1)


@cache
def largest_split_primes(n):
    # All selection calls exclude at most four values. Keep six per width.
    result = {}
    for bits in range(n.bit_length(), 62):
        limit = (1 << bits) - 1
        prime = limit - (limit - 1) % (2 * n)
        pool = []
        while prime >= 1 << (bits - 1) and len(pool) < 6:
            if prime64(prime):
                pool.append(prime)
            prime -= 2 * n
        if pool:
            result[bits] = pool
    return result


def bank_sizes(n, b0, b1, bp, high_keys, low_keys):
    native = n * 8 * (6 * high_keys + 2 * low_keys)
    return {"native_seeded_key_coefficient_bytes": native,
            "native_expanded_key_coefficient_bytes": 2 * native,
            "modeled_tight_seeded_key_coefficient_bytes": (
                n * (2 * high_keys * (b0 + b1 + bp) + low_keys * (b0 + bp)) // 8)}


@cache
def price_basis(n, ts, high_frames, low_frames, high_keys, low_keys):
    t = max(ts)
    p = prime_at(2, 2 * n)
    while p in ts:
        p = prime_at(p + 1, 2 * n)
    q_floor = first_tensor_floor(n, t)
    # For recurrent and bank byte minima at fixed widths the largest
    # admissible primes suffice. Q magnitudes then break equal-width ties.
    best = None
    for b0, p0 in largest_split_primes(n).items():
        q0s = [q for q in p0 if q > t and q != p and q not in ts][:2]
        if not q0s:
            continue
        for b1, p1 in largest_split_primes(n).items():
            q1s = [q for q in p1 if q != p and q not in ts][:2]
            valid = [(q0 * q1, q0, q1) for q0 in q0s for q1 in q1s
                     if q0 != q1 and q0 * q1 >= q_floor]
            if not valid:
                continue
            q, q0, q1 = min(valid)
            recurrent = n * (high_frames * (b0 + b1) + low_frames * b0) // 4
            banks = bank_sizes(n, b0, b1, p.bit_length(), high_keys, low_keys)
            first = recurrent + banks["modeled_tight_seeded_key_coefficient_bytes"]
            key = recurrent, first, q, q0, q1
            if best is None or key < best[0]:
                best = (key, b0, b1, banks)
    native = n * 16 * (2 * high_frames + low_frames)
    result = {"admissible_geometry": best is not None, "n": n, "t": list(ts),
              "first_tensor_variance_only_q_floor": q_floor, "native_recurrent_coefficient_bytes": native,
              "q1_frames": high_frames, "q0_frames": low_frames, "stock_key_objects_high_low": [high_keys, low_keys]}
    if best is not None:
        (recurrent, first, q, q0, q1), b0, b1, banks = best
        primes = {q0, q1, p, *ts}
        require(len(primes) == 3 + len(ts) and all(x % (2 * n) == 1 and prime64(x) for x in primes),
                "priced Q/P/t witness is invalid")
        result.update(q=[q0, q1], p=p, q_bits=[b0, b1], q_product=q, exposed_qp=q * p,
                      modeled_recurrent_tight_coefficient_bytes=recurrent,
                      modeled_first_tight_coefficient_bytes=first, **banks)
    return result


def group_layout(n, route_q, group, packing, interval=False):
    group = tuple(group)
    data = group_data(route_q, group)
    gain, diff, offset = data["panels"]
    if packing == "stock":
        frames = sum(ceil_div(count * PANEL, n) for count in (gain, diff, offset))
    elif packing == "raw_scalar_grant":
        frames = ceil_div(data["raw_scalar_slots"], n)
    elif packing == "public_gain_grant":
        frames = ceil_div(data["public_gain_slots"], n)
    else:
        raise ValueError("unknown packing")
    wanted = data["interval_codes" if interval else "quotient_codes"]
    t = prime_at(max(2, wanted), 2 * n)
    while t and data["energy_divisor"] % t == 0:
        t = prime_at(t + 1, 2 * n)
    require(t is not None, "state width exceeds the B266 plaintext prime limit")
    return {"roles": [ROLES[j] for j in group], "quantizers": [route_q[j] for j in group],
            "gain_difference_offset_panels": [gain, diff, offset], "q1_request_frames": frames,
            "raw_scalar_slots": data["raw_scalar_slots"],
            "aligned_first_product_vectors_floor": ceil_div(data["distinct_head_products"] * PANEL, n),
            "minimum_state_codes": wanted, "t": t, "q1_release_frames": int(0 in group),
            "q0_energy_frames": int(2 in group)}


def group_price(n, route_q, group, packing, boundary="separate_replies", interval=False):
    layout = group_layout(n, route_q, group, packing, interval)
    high = layout["q1_request_frames"] + layout["q1_release_frames"]
    low = layout["q0_energy_frames"]
    if boundary == "additional_numerator":
        high += int(1 in group and route_q[1] != route_q[0])
    elif boundary == "copack_energy_at_q1":
        low = 0
    result = price_basis(n, (layout["t"],), high, low, 2 + int(n == 8192), 4 * int(2 in group))
    return {**layout, **result, "packing": packing, "boundary": boundary}


def totals(parts):
    require(parts, "empty cost partition")
    if any(not part["admissible_geometry"] for part in parts):
        return {"admissible_geometry": False}
    keys = ("native_recurrent_coefficient_bytes", "modeled_recurrent_tight_coefficient_bytes",
            "native_seeded_key_coefficient_bytes", "native_expanded_key_coefficient_bytes",
            "modeled_first_tight_coefficient_bytes", "modeled_tight_seeded_key_coefficient_bytes")
    return {"admissible_geometry": True, **{k: sum(part[k] for part in parts) for k in keys}}


def best_split(route_q):
    independent, shared = [], []
    for part in PARTITIONS:
        for degrees in product(DEGREES, repeat=len(part)):
            pieces = [group_price(n, route_q, g, "raw_scalar_grant")
                      for n, g in zip(degrees, part, strict=True)]
            record = totals(pieces)
            transfer = not any(1 in group and 2 in group for group in part)
            if record["admissible_geometry"]:
                independent.append({**record, "groups": pieces,
                                    "requires_numerator_energy_transfer": transfer})
            if len(set(degrees)) != 1:
                continue
            n = degrees[0]
            ts = tuple(sorted({item["t"][0] for item in pieces}))
            shared_price = price_basis(n, ts, sum(g["q1_frames"] for g in pieces), sum(
                g["q0_frames"] for g in pieces), 2 + int(n == 8192), 4)
            if shared_price["admissible_geometry"]:
                shared.append({**shared_price, "roles_by_field_group": [g["roles"] for g in pieces],
                               "requires_numerator_energy_transfer": transfer})
    def best(options):
        if not options:
            return {"admissible_geometry": False}
        return min(options, key=lambda r: (r["modeled_recurrent_tight_coefficient_bytes"],
                                           r["modeled_first_tight_coefficient_bytes"]))
    return {"distinct_sized_banks_transfer_excluded": best(independent),
            "compatible_common_qp_bank_transfer_excluded": best(shared),
            "distinct_banks_colocated_after_ordinary_qp_screen": best(
                [r for r in independent if not r["requires_numerator_energy_transfer"] and all(
                    g["exposed_qp"] <= 1 << ORDINARY_SCREEN_BITS[g["n"]] for g in r["groups"])])}


def price_candidate(route_q):
    require(route_q[0] == FIXED_RELEASE and all(0 <= b <= 13 for q in route_q for b in q),
            "route does not fit the frozen experiment")
    common = {}
    for n in DEGREES:
        common[str(n)] = {
            "stock": group_price(n, route_q, (0, 1, 2), "stock"),
            "compact_raw": group_price(n, route_q, (0, 1, 2), "raw_scalar_grant"),
            "compact_raw_interval_no_quotient": group_price(
                n, route_q, (0, 1, 2), "raw_scalar_grant", interval=True),
            "compact_raw_extra_numerator": group_price(
                n, route_q, (0, 1, 2), "raw_scalar_grant", "additional_numerator"),
            "compact_raw_copack_return": group_price(
                n, route_q, (0, 1, 2), "raw_scalar_grant", "copack_energy_at_q1"),
            "public_gain_ownership_changed": group_price(n, route_q, (0, 1, 2), "public_gain_grant"),
        }
    return {"quantizers": dict(zip(ROLES, route_q, strict=True)),
            "common_field": common, "split_fields": best_split(route_q)}


def ckks_controls():
    b265 = incumbent_b265()
    b263 = ckks_wire()["small_p_singleton"]
    # Verify the two-limb widths of the bound B263 receipt before using them.
    b263_raw = strict_json(B263.read_bytes())
    expected_q = [36028797017456641, 9007199253921793]
    require(b263_raw["q"] == expected_q and b265["q"] == expected_q, "CKKS control basis changed")
    b0, b1 = map(int.bit_length, expected_q)
    packed = {}
    for n in DEGREES:
        request = ceil_div(QUERIES * HEADS + PANEL * (HEADS + 1), n)
        packed[str(n)] = {"request_frames": request, "q1_plus_one_q0_tight_coefficient_bytes_floor":
                          n * ((request + 1) * (b0 + b1) + b0) // 4}
    return {"B263_N4096": b263, "B265_N8192": b265, "same_free_raw_packing_grant": packed}


def chosen_routes(path):
    raw = strict_json(path.read_bytes())
    require(raw["frozen_candidate_count"] == 784 and raw["native_execution"] is False,
            "B324 price requires the frozen exact precision roster")
    charged = raw["all32_survivors"]["charged_perturbed"]
    require(charged == raw["all32_survivors"]["charged_nominal"], "charged B324 rosters diverged")
    # Include the smallest-unit normalization-only survivor as a diagnostic.
    relaxed = min(raw["all32_survivors"]["normalized_only_perturbed"],
                  key=lambda name: sum(map(int, name.rsplit("_E", 1)[1].split("-"))))
    chosen = dict.fromkeys([*charged, relaxed])
    for name in chosen:
        q = raw["detailed_candidates"][name]["quantizers"]
        chosen[name] = tuple(tuple(q[r]) for r in ROLES)
    return charged, relaxed, chosen


def replay(path):
    charged, relaxed, selected = chosen_routes(path)
    priced = {name: price_candidate(q) for name, q in {**CONTROL, **selected}.items()}
    cost = "modeled_recurrent_tight_coefficient_bytes"
    winners = {}
    for n in DEGREES:
        for form in ("stock", "compact_raw", "compact_raw_copack_return", "public_gain_ownership_changed"):
            options = [(r[cost], name) for name in charged if
                       (r := priced[name]["common_field"][str(n)][form])["admissible_geometry"]]
            winners[f"N{n}_{form}"] = min(options) if options else None
    for form in ("distinct_sized_banks_transfer_excluded", "compatible_common_qp_bank_transfer_excluded",
                 "distinct_banks_colocated_after_ordinary_qp_screen"):
        options = [(r[cost], name) for name in charged if
                   (r := priced[name]["split_fields"][form])["admissible_geometry"]]
        winners[form] = min(options) if options else None
    return {"schema": "mollu/b324-dual-quantizer-price/v1", "spec_sha256": file_sha256(SPEC),
            "ckks": ckks_controls(), "precision_archive_sha256": file_sha256(path),
            "all32_charged_perturbed_routes": charged, "normalization_only_diagnostic": relaxed,
            "minimums_modeled_tight_recurrent_coefficient_bytes": winners, "routes": priced,
            "b314_ordinary_qp_exposure_screen_bits": ORDINARY_SCREEN_BITS,
            "frozen_offset_f30_word_gcd": gcd(*(o for row in rows() for o in row[3])),
            "native_execution": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--precision", type=Path, default=PRECISION)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    rendered = json.dumps(replay(args.precision), sort_keys=True, indent=2) + "\n"
    if args.verify:
        require(RECEIPT.read_text() == rendered, "archived B324 wire comparison changed")
        print(f"Verified {RECEIPT.relative_to(ROOT)}")
    else:
        print(rendered, end="")


if __name__ == "__main__":
    main()
