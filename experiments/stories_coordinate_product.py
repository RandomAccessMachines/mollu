"""Replay exact paired B113 coordinate products and their masked lookup checks."""

import argparse
from collections import Counter
from hashlib import sha256
import json
import math
from pathlib import Path
from statistics import median

from experiments.stories_terminal_table import prime64


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
STEM = BENCH / "batch-113-coordinate-product"
SOURCES = ("go.sum", "stories_digit_product_test.go", "stories_digit_coordinate_test.go",
           "stories_masked_multivalue_test.go")
PROFILES = ((10, 48), (10, 64), (15, 48), (15, 64))


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def is_fingerprint(value):
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def paired_reports(timing):
    n = timing["n"]
    rows = []
    if [(profile["base_bits"], profile["word_bits"]) for profile in timing["profiles"]] != list(PROFILES):
        raise ValueError("incomplete coordinate profiles")
    for profile in timing["profiles"]:
        base_bits, precision = profile["base_bits"], profile["word_bits"]
        d = (59+base_bits-1)//base_bits
        base, top = 1 << base_bits, 1 << (59-base_bits*(d-1))
        low = 4*d*n << (2*(precision-1))
        high = low*(base*base//top+base+base//top)
        direct, fused = profile["direct_primes"], profile["fused_primes"]
        if direct[:len(fused)] != fused:
            raise ValueError("different NTT bases for a shared limb")
        for q, bound in ((direct, high), (fused, low)):
            if (not 2 <= len(q) <= 3 or len(set(q)) != len(q)
                    or any(type(v) is not int or not 0 < v < 2**61 or v % (2*n) != 1 or not prime64(v) for v in q)
                    or math.prod(q) <= bound or math.prod(q[:-1]) > bound):
                raise ValueError("bound or supported CRT limb count changed")
        cpus, walls, allocations = [[], []], [[], []], [[], []]
        ratios = []
        if len(profile["samples"]) != 8:
            raise ValueError("wrong paired sample count")
        for i, sample in enumerate(profile["samples"]):
            pair = sample["timings_direct_then_fused"]
            if (sample["pair"] != i or sample["first_arm"] != (i+base_bits+precision//16) % 2 or len(pair) != 2
                    or pair[0]["output_sha256"] != pair[1]["output_sha256"]
                    or not is_fingerprint(pair[0]["output_sha256"])):
                raise ValueError("unpaired plans or nonidentical rounded output")
            for side, reading in enumerate(pair):
                if min(reading["cpu_ns"], reading["wall_ns"], reading["allocated_bytes"]) <= 0:
                    raise ValueError("incomplete local timing")
                cpus[side].append(reading["cpu_ns"])
                walls[side].append(reading["wall_ns"])
                allocations[side].append(reading["allocated_bytes"])
            ratios.append(pair[1]["cpu_ns"]/pair[0]["cpu_ns"])
        rows.append({"base_bits": base_bits, "word_bits": precision, "prime_counts_direct_fused": [len(direct), len(fused)],
                     "pair_count": len(ratios), "median_cpu_ns_direct_fused": list(map(median, cpus)),
                     "median_wall_ns_direct_fused": list(map(median, walls)),
                     "median_allocated_bytes_direct_fused": list(map(median, allocations)),
                     "paired_cpu_ratio_median": median(ratios), "paired_cpu_ratio_range": [min(ratios), max(ratios)],
                     "fused_cpu_pair_wins": sum(ratio < 1 for ratio in ratios)})
    return rows


def lookup_report(raw, sources):
    fixture = BENCH / "batch-102-categorical-cubic-fixture.json"
    expected = {"schema": "mollu/batch-111/digit-lookup/v1", "fixture_sha256": digest(fixture),
                "source_degree": 2048, "source_profile": "b106/d3", "target_modulus_bits": 59,
                "gomaxprocs": 2, "gogc": "100", "gomemlimit": "2000MiB"}
    if (any(raw.get(k) != v for k, v in expected.items())
            or [draw["draw"] for draw in raw["draws"]] != [0, 1]
            or any(digest(ROOT/"experiments/quantized"/src) != sha for src, sha in raw["sources_sha256"].items())):
        raise ValueError("incompatible masked lookup evidence")
    observed = Counter()
    passes = Counter()
    distinct_by_precision = 0
    for draw in raw["draws"]:
        for probe in draw["probes"]:
            for reading in probe["readings"]:
                for item in reading.get("product_diagnostics", []):
                    if item is None:
                        continue
                    lhs = (draw["draw"], probe["label"], reading["base_bits"])
                    true_product = probe["coefficient_a3"]*probe["gap_integer"]
                    if (item["kind"] != "b113/coordinate-lookup/v1" or reading["layout"] != "clean"
                            or item["source_sha256"] != sources["stories_digit_coordinate_test.go"]
                            or abs(probe["address_displacement"]) > 10 or [v["bits"] for v in item["precisions"]] != [48, 64]):
                        raise ValueError("detached real input or precision roster")
                    observed[lhs] += 1
                    passes.update(v["bits"] for v in item["precisions"] if v["passes"])
                    for value in item["precisions"]:
                        if (not is_fingerprint(value["identical_words_sha256"]) or value["target"] != true_product
                                or not -(1 << 58) <= value["observed"] < 1 << 58
                                or value["passes"] != (value["target"] == value["observed"])):
                            raise ValueError("invalid exact product evaluation")
                    distinct_by_precision += int(item["precisions"][0]["observed"] != item["precisions"][1]["observed"])
    expected = {(draw, label, base) for draw in (0, 1) for label in ("witness:5:113:0", "model:273:426:5") for base in (10, 15)}
    if observed != Counter({k: 1 for k in expected}):
        raise ValueError("incomplete real coordinate pairs")
    return {"real_same_precision_identical_products": 2*len(observed),
            "real_cases_per_precision": len(observed), "real_passes_by_word_bits": {str(p): passes[p] for p in (48, 64)},
            "cases_where_decoded_result_varies_by_precision": distinct_by_precision}


def replay(timing_path, lookup_path, binary=None):
    timing, lookup = (json.loads(path.read_bytes()) for path in (timing_path, lookup_path))
    sources = {name: digest(ROOT/"experiments/quantized"/name) for name in SOURCES}
    if (timing["schema"] != "mollu/batch-113/coordinate-product/v1" or timing["n"] != 2048
            or timing["seed"] != 20261203 or timing["sources_sha256"] != sources
            or timing["gomaxprocs"] != 2 or timing["gogc"] != "100" or timing["gomemlimit"] != "1500MiB"
            or timing["binary_sha256"] != lookup["binary_sha256"]
            or (binary and timing["binary_sha256"] != digest(binary))):
        raise ValueError("detached coordinate-product evidence")
    return {"schema": "mollu/batch-113/coordinate-product-replay/v1", "timing_sha256": digest(timing_path),
            "lookup_sha256": digest(lookup_path), "timing": paired_reports(timing), "lookup": lookup_report(lookup, sources)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--timing", type=Path, default=Path(str(STEM)+"-timing.json"))
    parser.add_argument("--lookup", type=Path, default=Path(str(STEM)+"-lookup.json"))
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    encoded = json.dumps(replay(args.timing, args.lookup, args.binary), indent=2, sort_keys=True, allow_nan=False)+"\n"
    if args.verify:
        if args.verify.read_text() != encoded:
            raise ValueError("archived coordinate-product replay differs")
    else:
        print(encoded, end="")


if __name__ == "__main__":
    main()
