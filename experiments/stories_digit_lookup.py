"""Replay the scalar and all-ring digit lookup evidence without secret keys."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
from statistics import median

from experiments.stories_categorical_cubic import B102, ROOT, archived, emit, folded_words


B111 = ROOT / "benchmarks/batch-111-digit-lookup"
SOURCES = (
    "stories_digit_lookup_test.go", "stories_raised_cubic_test.go", "stories_categorical_cubic_test.go",
    "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum",
)
PROBES = (
    "witness:5:113:0", "model:259:421:0", "model:259:421:1", "model:273:426:5",
    "edge:-272:1", "edge:272:-1", "limit:-4864", "limit:4864",
)
PROFILES = ((15, "clean", 1), (15, "interleaved", 2), (10, "clean", 1), (10, "interleaved", 2))
MODULUS_BITS = 59
TORUS = 1 << 64
HALF = TORUS >> 1
DEGREE = 2048


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def centered(value, modulus):
    half = modulus // 2
    return (value+half) % modulus-half


def torus_word(word, bits, plane):
    return word << (64-min(MODULUS_BITS, bits*(plane+1)))


def at_address(table, address):
    addr = address % 2048
    word = table[(addr % 1024)//8][3]
    return -word if addr >= 1024 else word


def native_word(table, address, i, bits, plane, width):
    if width == 1 and i % 2:
        return 0
    position = i+plane % width
    native_plane = plane//width*width+position % 2 if width == 2 else plane
    return torus_word(at_address(table, address+position//2), bits, native_plane)


def cell_bounds(delta, word, bits, keep):
    previous = (0, 0)
    for plane, (low, high) in enumerate(delta[:keep]):
        diagonal = 1 << min(bits, MODULUS_BITS-bits*plane)
        yield diagonal*low-previous[1], diagonal*high-previous[0]
        previous = (low, high)
    if keep < len(delta):
        omitted = torus_word(word, bits, keep-1)
        yield -omitted-previous[1], -omitted-previous[0]


def absolute_bounds(low, high):
    peak = max(abs(low), abs(high))
    return (0 if low <= 0 <= high else min(abs(low), abs(high))), peak


def check_prefixes(table, probe, reading, bits, width, keep_counts):
    address = probe["coarse_address"]
    zero_word = at_address(table, address)
    if zero_word != probe["coefficient_a3"]:
        raise ValueError("constant rotates to a different table word")
    zero = reading["coefficient_zero_torus_errors"]
    peaks = reading["peak_native_torus_errors"]
    depth = (MODULUS_BITS+bits-1)//bits
    if (len(zero) != depth or len(peaks) != depth
            or not all(-HALF <= error < HALF and abs(error) <= peak <= HALF for error, peak in zip(zero, peaks))):
        raise ValueError("invalid native phase error report")
    report = reading["prefixes"]
    if [row["planes"] for row in report] != list(keep_counts):
        raise ValueError("missing prefix")
    for keep, row in zip(keep_counts, report):
        cells = [low for low, high in cell_bounds([(x, x) for x in zero], zero_word, bits, keep)]
        shift = sum(((x+HALF)//TORUS) << (bits*j) for j, x in enumerate(cells))
        if (row["rotations"] != (keep+width-1)//width
                or row["decoded_word_at_zero"] != centered(zero_word+shift, 1 << MODULUS_BITS)
                or int(row["coefficient_zero_peak_cell_numerator"]) != max(map(abs, cells))
                or row["coefficient_zero_cells_at_or_beyond_half"] != sum(abs(x) >= HALF for x in cells)):
            raise ValueError("constant digit decoding does not replay")

    # Use public ideal signals and observed native per-plane maxima to enclose
    # every centered digit residual. An interval crossing a torus or rounding
    # boundary contributes an unknown coefficient instead of a claimed match.
    bounds = [[0, 0, 0, 0, 0, 0] for _ in report]
    for i in range(DEGREE):
        word = 0 if i % 2 else at_address(table, address+i//2)
        delta = []
        for plane, peak in enumerate(peaks):
            nominal = centered(native_word(table, address, i, bits, plane, width)-torus_word(word, bits, plane), TORUS)
            low, high = nominal-peak, nominal+peak
            delta.append((low, high) if -HALF <= low and high < HALF else (-HALF, HALF-1))
        for keep, stats in zip(keep_counts, bounds):
            shift, ambiguous = 0, False
            for plane, (low, high) in enumerate(cell_bounds(delta, word, bits, keep)):
                minimum, maximum = absolute_bounds(low, high)
                stats[2] += minimum >= HALF
                stats[3] += maximum >= HALF
                stats[4] = max(stats[4], minimum)
                stats[5] = max(stats[5], maximum)
                left, right = (low+HALF)//TORUS, (high+HALF)//TORUS
                ambiguous |= left != right
                shift += left << (bits*plane)
            if ambiguous:
                stats[1] += 1
            elif shift % (1 << MODULUS_BITS):
                stats[0] += 1
                stats[1] += 1
    for row, (minwrong, maxwrong, mincells, maxcells, minpeak, maxpeak) in zip(report, bounds):
        if (not minwrong <= row["wrong_ring_coefficients"] <= maxwrong
                or not mincells <= row["digit_cells_at_or_beyond_half"] <= maxcells
                or not minpeak <= int(row["peak_cell_numerator"]) <= maxpeak):
            raise ValueError("all-ring diagnosis contradicts native residual bounds")
    return [stats[1]-stats[0] for stats in bounds]


def replay(raw_path, binary=None):
    fixture_path = archived(B102)
    fixture, raw = (json.loads(file.read_bytes()) for file in (fixture_path, raw_path))
    if (raw["schema"] != "mollu/batch-111/digit-lookup/v1" or raw["source_profile"] != "b106/d3"
            or raw["source_degree"] != DEGREE or raw["target_modulus_bits"] != MODULUS_BITS
            or raw["gomaxprocs"] != 2 or raw["gogc"] != "100" or raw["gomemlimit"] != "2000MiB"
            or raw["fixture_sha256"] != digest(fixture_path)
            or raw["sources_sha256"] != {name: digest(ROOT/"experiments/quantized"/name) for name in SOURCES}
            or (binary is not None and raw["binary_sha256"] != digest(binary))):
        raise ValueError("wrong or detached digit lookup fixture")
    draws = raw["draws"]
    if [d["draw"] for d in draws] != [0, 1] or len({d["key_sha256"] for d in draws}) != 2:
        raise ValueError("expected two distinct lookup banks")
    fixture_words = {probe["label"]: probe["gap_word"] for probe in fixture["probes"]}
    fixture_words["witness:5:113:0"] = 126909080447
    rows = [probe for draw in draws for probe in draw["probes"]]
    if len({row["input_sha256"] for row in rows}) != 16:
        raise ValueError("missing independent lookup packets")
    table = folded_words(fixture)
    cells = [[] for _ in PROFILES]
    unknown = [[0]*4 for _ in PROFILES]
    for draw in draws:
        if draw["serialized_key_bytes"] != 123863080 or tuple(probe["label"] for probe in draw["probes"]) != PROBES:
            raise ValueError("wrong lookup key footprint or probe roster")
        for j, probe in enumerate(draw["probes"]):
            gap_word = fixture_words[probe["label"]]
            gap_round, tail = divmod(gap_word, 1 << 31)
            gap = gap_round + (tail > (1 << 30) or tail == (1 << 30) and gap_round % 2 == 1)
            if (probe["gap_word"] != gap_word or probe["gap_integer"] != gap or probe["first_arm"] != (draw["draw"]+j) % 4
                    or not -1024 <= probe["coarse_address"] < 1024 or probe["nominal_address"] != gap_word >> 35
                    or probe["address_displacement"] != probe["coarse_address"]-probe["nominal_address"]):
                raise ValueError("wrong rotated address or gap word")
            for arm, ((bits, name, width), reading) in enumerate(zip(PROFILES, probe["readings"], strict=True)):
                depth = (MODULUS_BITS+bits-1)//bits
                keeps = (1, 2, 3 if bits == 15 else 4, depth)
                if (reading["base_bits"], reading["layout"], reading["full_rotations"]) != (bits, name, depth//width):
                    raise ValueError("wrong rotation accounting")
                uncert = check_prefixes(table, probe, reading, bits, width, keeps)
                for i, u in enumerate(uncert):
                    unknown[arm][i] += u
                cells[arm].append((probe["coefficient_a3"], reading))
    arms = []
    for k, ((bits, name, _), lane) in enumerate(zip(PROFILES, cells)):
        prefixes = []
        for j in range(4):
            rows_for_prefix = [(word, r["prefixes"][j]) for word, r in lane]
            prefixes.append({
                "planes": rows_for_prefix[0][1]["planes"],
                "rotations": rows_for_prefix[0][1]["rotations"],
                "constant_words_correct": sum(word == r["decoded_word_at_zero"] for word, r in rows_for_prefix),
                "ring_outputs_correct": sum(r["wrong_ring_coefficients"] == 0 for _, r in rows_for_prefix),
                "strict_cell_passes": sum(r["digit_cells_at_or_beyond_half"] == 0 for _, r in rows_for_prefix),
                "wrong_ring_coefficients": sum(r["wrong_ring_coefficients"] for _, r in rows_for_prefix),
                "maximum_cell_numerator": str(max(int(r["peak_cell_numerator"]) for _, r in rows_for_prefix)),
                "wrong_count_interval_width": unknown[k][j],
            })
        arms.append({"base_bits": bits, "layout": name, "prefixes": prefixes,
                     "median_cpu_ns": median(r["lookup_process_cpu_ns"] for _, r in lane),
                     "median_wall_ns": median(r["lookup_wall_ns"] for _, r in lane),
                     "peak_native_torus_error_words": max(max(r["peak_native_torus_errors"]) for _, r in lane),
                     "maximum_allocated_bytes": max(r["lookup_allocated_bytes"] for _, r in lane)})
    return {"schema": "mollu/batch-111/digit-lookup-replay/v1", "raw_sha256": digest(raw_path), "arms": arms,
            "fixture_sha256": digest(fixture_path), "serialized_bank_bytes": [d["serialized_key_bytes"] for d in draws],
            "probe_count": len(rows), "max_address_displacement": max(abs(row["address_displacement"]) for row in rows),
            "address_limit_misses": sum(abs(row["address_displacement"]) > 10 for row in rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=Path(str(B111)+"-raw.json"))
    parser.add_argument("--binary", type=Path)
    args = parser.parse_args()
    emit(replay(args.raw, args.binary))


if __name__ == "__main__":
    main()
