"""Replay the protected lift and slot gates, key caps, and diagnostic costs."""

from fractions import Fraction
import json
from statistics import median

from experiments.replay_projection_ingress import F20, require
from experiments.stories_nibble_table_fold import prime64
from experiments.stories_projection_ingress import BENCH, ROOT, digest


SLOT_LEAF = "stories_packed_gain_slots_test.go"
INITIAL_LEAF = "f885d9455bc1dd03d3343a17a3895ce42597bb129a02d09136b7e0fc5684ade0"
CKKS_COMPLETE_NS = 241_889_500
CKKS_COMPLETE_KEYS = 81_795_910


def galois_sizes(n, caps):
    return {f"ckks_galois_{key}_q{cap}": 32+(cap+1)*(48+2*(cap+2)*(8*n+8))
            for key, cap in caps.items()}


def read(name, projected=False, initial=False):
    raw = json.loads((BENCH / name).read_bytes(), parse_constant=lambda word: require(False, word))
    mode = raw["mode"]
    n, lanes, draws = {"small": (1024, 6, 1), "diagnostic": (16384, 32, 4)}[mode]
    require(raw["fixture_sha256"] == digest(F20) and raw["stable"] and len(raw["binary_sha256"]) == 64
            and 1 << raw["log_n"] == n and raw["lanes"] == lanes and len(raw["draws"]) == draws
            and raw["gomaxprocs"] == 2 and raw["gogc"] == "100" and raw["gomemlimit"] == "2000MiB"
            and raw["timing_eligibility"] == "diagnostic", "run binding")
    sources = ROOT / "experiments/quantized"
    for source, expected in raw["source_sha256"].items():
        actual = INITIAL_LEAF if initial and source == SLOT_LEAF else digest(sources / source)
        require(actual == expected, f"changed source {source}")

    profile, q, p, deep = (raw[key] for key in ("phase_profile", "q", "p", "deep_q"))
    require(q[0] == profile["q0"] == profile["k"]*profile["t"]+40
            and profile["remainder"] == 40 and len(q) == 5 and len(deep) == 21 and deep[:5] == q
            and len(p) == 1 and len(set(deep+p+[profile["t"]])) == 23
            and all(prime64(x) and x % (2*n) == 1 for x in deep+p+[profile["t"]])
            and raw["low_base_two"] == 21 and raw["sparse_weight"] == 32 and raw["dft_levels"] == [1, 1, 1], "lift basis")
    caps, deep_caps = raw["galois_caps"], raw["deep_galois_caps"]
    local_keys = galois_sizes(n, caps)
    deep_bytes = sum(galois_sizes(n, deep_caps).values())
    require(deep_caps == {key: level+16 for key, level in caps.items()}
            and deep_bytes == raw["deep_galois_serialized_bytes_model"], "deep cap geometry")
    if n == 16384:
        expected_caps = [1]*2 + ([2]*6+[3]*10+[4]*6 if projected else [4]*30 if initial else [2]*10+[3]*10+[4]*10)
        require(sorted(caps.values()) == expected_caps, "actual Galois levels")
    if projected:
        require(raw["projected_rows"] == 16 and 1 << raw["input_dft_logslots"] == n//8, "logical sparse transform")
    else:
        require(raw["merge_shift"] == 512 if n == 16384 else raw["merge_shift"] > 0, "split merge layout")

    blocks = []
    for draw in raw["draws"]:
        material = {row["name"]: row["bytes"] for row in draw["published_material"]}
        require(material == local_keys | other_keys(n, projected), "serialized key geometry or missing key")
        for section in ("warmup", "packet"):
            packet = draw[section]
            require(packet["gate"] and packet["input_stable"] and packet["selected"] == 8*lanes
                    and sum(packet["selected_per_half"]) == 8*lanes and packet["output_level"] == 0
                    and abs(packet["output_log_scale"]-39) < 1e-10 and len(packet["input"]) == 9,
                    "packet structure or metadata")
            if n == 16384:
                require(packet["selected_per_half"] == [160, 96], "selected coefficient split")
            if projected:
                require(packet["logical_projection_slots"] == n//4, "repacked period")
            else:
                dense = packet["dense_raise"]
                require(2*dense["absolute_carry_peak"] <= dense["secret_weight"]+1, "dense carry bound")
            s = packet["sparse_raise"]
            require(s["secret_weight"] == 32 and s["selected_absolute_carry_peak"] <= s["absolute_carry_peak"] <= 16
                    and 0 <= s["maximum_selected_gap_error"] <= 1/8192, "sparse carry or aligned phase")
            for field in ("max_return_phase_error_turns", "max_split_error_turns", "max_merged_error_turns", "max_unselected_slot_magnitude"):
                require(0 <= packet[field] <= packet["merged_phase_tolerance"] == 1e-6, f"phase gate {field}")
        blocks.append(draw["packet"])
    return {
        "q_times_p": str(product(q+p)),
        "deep_q_times_p": str(product(deep+p)),
        "deep_galois_bytes_modeled": deep_bytes,
        "active_key_bytes": sum(material.values()),
        "input_bytes": sum(row["bytes"] for row in blocks[0]["input"]),
        "output_bytes": blocks[0]["output"]["bytes"],
        "observations": [{field: row[field] for field in ("online_process_cpu_ns", "bgv_dot_process_cpu_ns",
                           "aligned_trace_process_cpu_ns", "low_switch_process_cpu_ns", "center_and_return_process_cpu_ns",
                           "split_coeff_to_slots_process_cpu_ns", "mask_and_merge_process_cpu_ns", "online_allocated_bytes")}
                         for row in blocks],
        "sparse_peaks": [x["sparse_raise"]["absolute_carry_peak"] for x in blocks],
        "maximum_turn_error": max(x[s]["max_merged_error_turns"] for x in raw["draws"] for s in ("warmup", "packet")),
    }


def product(values):
    result = 1
    for value in values:
        result *= value
    return result


def other_keys(n, projected):
    limb = n*8+8
    row = 8+2*(16+6*limb)
    material = {f"sparse_residue_{i}": row for i in range(16)} if projected else {"one_row_sparse_to_dense_qp": row}
    return material | {
        "bgv_relin": 16+2*(48+6*limb),
        "bgv_trace_0": 32+48+4*limb,
        "bgv_trace_1": 32+48+4*limb,
        "low_dense_to_sparse_q0": 24+3*(40+2*limb),
    }


def main():
    read("batch-165-slots-small-raw.json")
    read("batch-166-projected-small-raw.json", projected=True)
    stock = read("batch-165-top-capped-slots-full-raw.json", initial=True)
    capped = read("batch-165-slots-full-raw.json")
    projected = read("batch-166-projected-full-raw.json", projected=True)
    baseline = json.loads((BENCH / "batch-154-projection-diagnostic-raw.json").read_text())
    ordinary = [arm["packet"]["online_process_cpu_ns"] for block in baseline["draws"] for arm in block["arms"] if arm["arm"] == "composed"]
    require(median(ordinary) == CKKS_COMPLETE_NS, "composed comparator changed")
    capped_cpu, projected_cpu = (median(x["online_process_cpu_ns"] for x in arm["observations"]) for arm in (capped, projected))
    print(json.dumps({"schema": "mollu/batches-165-166/slot-transport-replay/v1", "timing": "unpaired diagnostic",
                      "dense_matrix_top": stock, "dense_consumer_caps": capped, "projected_consumer_caps": projected,
                      "ckks_complete_cpu_ns": CKKS_COMPLETE_NS, "ckks_complete_keys": CKKS_COMPLETE_KEYS,
                      "projected_over_dense_cpu_ratio": str(Fraction(projected_cpu)/Fraction(capped_cpu)),
                      "remaining_against_composed_cpu_ns": CKKS_COMPLETE_NS-projected_cpu},
                     sort_keys=True, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
