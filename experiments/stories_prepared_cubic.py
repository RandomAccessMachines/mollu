"""Replay the prepared-power and Horner cubic continuation from public sidecars."""

import argparse
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit, folded_words
from experiments.stories_digit_lookup import (
    HALF,
    TORUS,
    SOURCES,
    centered,
    cell_bounds,
    digest,
    torus_word,
)


RAW = ROOT / "benchmarks/batch-116-prepared-cubic-raw.json"
PROBES = ("witness:5:113:0", "model:273:426:5", "edge:272:-1", "limit:-4864")
MODULUS = 1 << 59
BITS = 10
DEPTH = 6
ARITY = (2, 3, 5)
ADDITIONAL_SOURCES = ("stories_asymmetric_digit_product_test.go", "stories_prepared_cubic_test.go")


def row_at_address(table, address):
    position = address % 2048
    row = table[(position % 1024)//8]
    return [(-v if position >= 1024 else v) for v in row]


def check_selected(record, expected):
    phases = record["selected_torus_phases"]
    if (len(phases) != DEPTH or record["expected_at_zero"] != expected
            or not all(-HALF <= x < HALF for x in phases)):
        raise ValueError("wrong coefficient-zero phase sample")
    deltas = [centered(x-torus_word(expected, BITS, i), TORUS) for i, x in enumerate(phases)]
    cells = [low for low, _ in cell_bounds([(x, x) for x in deltas], expected, BITS, DEPTH)]
    change = sum(((x+HALF)//TORUS) << (BITS*i) for i, x in enumerate(cells))
    decoded = centered(expected+change, MODULUS)
    reduced = centered(expected, MODULUS)
    residual = record["lift_residual"]
    peak = max(map(abs, cells))
    mismatches = record["even_coefficient_mismatches"]
    if (residual["planes"] != DEPTH or residual["decoded_word_at_zero"] != decoded
            or int(residual["coefficient_zero_peak_cell_numerator"]) != peak
            or residual["coefficient_zero_cells_at_or_beyond_half"] != sum(abs(x) >= HALF for x in cells)
            or not (decoded != reduced) <= mismatches <= min(1024, residual["wrong_ring_coefficients"])
            or not mismatches <= residual["wrong_ring_coefficients"] <= 2048):
        raise ValueError("inconsistent lifted cubic diagnosis")
    return {"decoded_at_zero": decoded, "exact_at_zero": decoded == reduced, "even_mismatches": mismatches,
            "ring_mismatches": residual["wrong_ring_coefficients"], "zero_peak_cell_numerator": str(peak)}


def check_power_issuance(rows, gap, hashes):
    if len(rows) != len(ARITY):
        raise ValueError("wrong fixed power roster")
    for exponent, (entry, width) in enumerate(zip(rows, ARITY, strict=True), start=1):
        digits = entry["balanced_digits"]
        word = sum(x << (BITS*i) for i, x in enumerate(digits))
        bank = entry["sha256"]
        if (len(digits) != width or word != gap**exponent or entry["word"] != word
                or not all(-512 <= value < 512 for value in digits)
                or entry["serialized_bytes"] != width*(32+4*3*2048*8)
                or min(entry["issue_wall_ns"], entry["issue_process_cpu_ns"]) <= 0
                or len(bank) != 64 or any(c not in "0123456789abcdef" for c in bank) or bank in hashes):
            raise ValueError("detached prepared gap-power issuance")
        hashes.add(bank)


def replay(raw, binary=None):
    fixture = archived(B102)
    record, data = (json.loads(path.read_bytes()) for path in (raw, fixture))
    if (record["schema"] != "mollu/batch-116/prepared-cubic/v1" or record["source_profile"] != "b106/d3"
            or record["source_degree"] != 2048 or record["target_modulus_bits"] != 59 or record["base_bits"] != BITS
            or record["gomaxprocs"] != 2 or record["gogc"] != "100" or record["gomemlimit"] != "2000MiB"
            or record["fixture_sha256"] != digest(fixture)
            or (binary is not None and record["binary_sha256"] != digest(binary))
            or record["sources_sha256"] != {name: digest(ROOT/"experiments/quantized"/name) for name in SOURCES+ADDITIONAL_SOURCES}):
        raise ValueError("wrong cubic source or input configuration")
    draws = record["draws"]
    if [row["draw"] for row in draws] != [0, 1] or len({row["key_sha256"] for row in draws}) != 2:
        raise ValueError("wrong key draw roster")
    models = {row["label"]: row["gap_word"] for row in data["probes"]}
    models[PROBES[0]] = 126909080447
    table = folded_words(data)
    hashes, packets, observations = set(), set(), []
    lookups, issued_cpu = [], [[], [], []]
    for draw in draws:
        if draw["serialized_key_bytes"] != 123863080 or tuple(x["label"] for x in draw["probes"]) != PROBES:
            raise ValueError("wrong probe roster or evaluation key size")
        for i, probe in enumerate(draw["probes"]):
            label = probe["label"]
            gap_word = models[label]
            low, remainder = divmod(gap_word, 1 << 31)
            gap = low + (remainder > 1 << 30 or remainder == 1 << 30 and low % 2 == 1)
            address = probe["coarse_address"]
            displacement = address - (gap_word >> 35)
            packet = probe["input_sha256"]
            if (probe["gap_word"] != gap_word or probe["gap_integer"] != gap or not -1024 <= address < 1024
                    or probe["address_displacement"] != displacement or probe["first_arm"] != (draw["draw"]+i) % 2
                    or probe["lookup_rotations"] != 11 or min(probe["lookup_wall_ns"], probe["lookup_process_cpu_ns"]) <= 0
                    or probe["lookup_allocated_bytes"] < 0 or len(packet) != 64 or packet in packets):
                raise ValueError("wrong cubic packet or lookup shape")
            packets.add(packet)
            check_power_issuance(probe["prepared_powers"], gap, hashes)
            for k, entry in enumerate(probe["prepared_powers"]):
                issued_cpu[k].append(entry["issue_process_cpu_ns"])
            lookups.append(probe["lookup_process_cpu_ns"])
            a0, a1, a2, a3 = [v << shift for v, shift in zip(row_at_address(table, address), (27, 18, 9, 0), strict=True)]
            if len(probe["tiles"]) != 2 or probe["tiles"][0]["selected_torus_phases"][0] != 0:
                raise ValueError("omitted public plane is not zero")
            inputs = [check_selected(p, v) for p, v in zip(probe["tiles"], (a0, a2), strict=True)]
            high = a2+gap*a3
            linear = a1+gap*high
            target = a0+gap*linear
            direct_low = a0+gap*a1
            direct_middle = direct_low+gap**2*a2
            controls = (("horner", (11, 11, 11), (high, linear, target)),
                        ("prepared_powers", (9, 15, 20), (direct_low, direct_middle, target)))
            for arm, (name, products, targets) in zip(probe["arms"], controls, strict=True):
                if (arm["name"] != name or tuple(arm["external_products"]) != products
                        or min(arm["product_wall_ns"], arm["product_process_cpu_ns"]) <= 0 or arm["product_allocated_bytes"] < 0):
                    raise ValueError("detached product shape or cost")
                stages = [check_selected(x, t) for x, t in zip(arm["stages"], targets, strict=True)]
                observations.append({"draw": draw["draw"], "label": label, "arm": name, "address_displacement": displacement,
                                     "target_at_zero": target, "input_tiles_exact": all(x["ring_mismatches"] == 0 for x in inputs),
                                     "stages": stages, "product_cpu_ns": arm["product_process_cpu_ns"]})
    profiles = []
    for name, _, _ in controls:
        rows = [r for r in observations if r["arm"] == name]
        profiles.append({"arm": name, "select_passes": sum(x["stages"][-1]["exact_at_zero"] for x in rows),
                         "even_ring_passes": sum(x["stages"][-1]["even_mismatches"] == 0 for x in rows),
                         "entire_ring_passes": sum(x["stages"][-1]["ring_mismatches"] == 0 for x in rows),
                         "complete_passes": sum(x["input_tiles_exact"] and abs(x["address_displacement"]) <= 10
                                                and x["stages"][-1]["ring_mismatches"] == 0 for x in rows),
                         "product_median_cpu_ns": median(x["product_cpu_ns"] for x in rows),
                         "peak_selected_cell": str(max(int(x["stages"][-1]["zero_peak_cell_numerator"]) for x in rows))})
    return {"schema": "mollu/batch-116/prepared-cubic-replay/v1", "raw_sha256": digest(raw), "observations": observations,
            "profiles": profiles, "lookup_median_cpu_ns": median(lookups),
            "per_power_median_issue_cpu_ns": [median(rows) for rows in issued_cpu],
            "per_power_issued_bytes": [n*196640 for n in ARITY], "key_count": len(draws)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.raw, args.binary))


if __name__ == "__main__":
    main()
