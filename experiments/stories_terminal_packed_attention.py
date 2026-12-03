"""Generate and replay the 32-lane terminal CKKS control."""

import argparse
import json
import math
import os
from pathlib import Path
import re
from statistics import median

from experiments.capture_stories_ffn import CHECKPOINT_HASH
from experiments.stories_categorical_cubic import B089, B102, ROOT, archived, emit
from experiments.stories_modular_value import digest
from experiments.stories_quantized_full_value import load, nonnegative_integer


B109 = ROOT / "benchmarks/batch-109-modular-value-fixture.json"
SOURCE = ROOT / "experiments/quantized"
SOURCES = (
    "go.sum",
    "stories_terminal_packed_attention_test.go",
    "stories_packed_attention_test.go",
    "stories_odd_gap_gate_test.go",
    "stories_ffn_ckks_test.go",
    "stories_masked_multivalue_test.go",
)
WARMUP = (490, 505)
SINGLES = ((259, 421), (423, 111), (416, 457), (346, 62))
ROSTER = SINGLES + tuple(((17 + 73 * i) % 512, (53 + 109 * i) % 512) for i in range(28))
GATE = 1 / 2000
SLOTS = 16384


def fixture_inputs():
    return {
        "b089_sha256": digest(B089),
        "b102_sha256": digest(archived(B102)),
        "b109_sha256": digest(B109),
    }


def archived_terminals():
    fixture = archived(B102)
    b102, b109 = (json.loads(path.read_bytes()) for path in (fixture, B109))
    if b109["b102_sha256"] != digest(fixture) or b109["value_frac"] != 13:
        raise ValueError("detached archived value fixture")
    retained = {}
    phase = {primary["label"]: primary["gap_word"] for primary in b102["probes"]}
    for lookup, row, second in zip(b102["model_pairs"], *b109["cases"], strict=True):
        u = tuple(row["tokens"])
        if tuple(lookup["tokens"]) != u or any(
            row[k] != second[k] for k in ("tokens", "u", "v", "real_target")
        ):
            raise ValueError("archived pairs or unary inputs differ by draw")
        retained[u] = {k: row[k] for k in ("tokens", "u", "v", "real_target")}
        retained[u]["gap_words"] = [phase[label] for label in lookup["probes"]]
    return {u: retained[u] for u in (*SINGLES, WARMUP)}


def make(checkpoint):
    import numpy as np
    from experiments.stories_modular_attention import model_inputs

    env = ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "VECLIB_MAXIMUM_THREADS")
    if any(os.environ.get(key) != "1" for key in env):
        raise ValueError("use one worker for the pinned binary64 fixture generation")
    projected, gates, words = model_inputs(checkpoint)
    retained = archived_terminals()

    def packet(pair):
        previous, current = pair
        u, v = projected[:, previous, :], projected[:, current, :]
        z = ((u + v) * 0.5 + (gates[:, previous, current, None] - 0.5) * (u - v)).sum(
            axis=0
        )
        result = {
            "tokens": list(pair),
            "real_target": z.tolist(),
            "gap_words": words[:, previous, current].tolist(),
            "u": np.rint(u * (1 << 13)).astype(np.int64).tolist(),
            "v": np.rint(v * (1 << 13)).astype(np.int64).tolist(),
        }
        if pair in retained:
            old = retained[pair]
            if any(
                old[k] != result[k] for k in ("tokens", "u", "v", "gap_words")
            ) or not np.allclose(
                old["real_target"], result["real_target"], rtol=0, atol=5e-14
            ):
                raise ValueError(
                    "checkpoint re-evaluation disagrees with archived B110 input"
                )
            return old
        return result

    return {
        "schema": "mollu/batch-132/terminal-packed-attention-fixture/v1",
        **fixture_inputs(),
        "checkpoint_sha256": CHECKPOINT_HASH,
        "value_frac": 13,
        "gap_frac": 40,
        "numpy_version": np.__version__,
        "generation_source_sha256": digest(Path(__file__)),
        "warmup": packet(WARMUP),
        "pairs": [packet(pair) for pair in ROSTER],
    }


def verify_fixture(fixture):
    data = json.loads(fixture.read_bytes())
    if (
        data["schema"] != "mollu/batch-132/terminal-packed-attention-fixture/v1"
        or data["checkpoint_sha256"] != CHECKPOINT_HASH
        or (data["gap_frac"], data["value_frac"]) != (40, 13)
        or any(data[k] != v for k, v in fixture_inputs().items())
        or tuple(tuple(r["tokens"]) for r in data["pairs"]) != ROSTER
        or tuple(data["warmup"]["tokens"]) != WARMUP
    ):
        raise ValueError("detached frozen roster")
    paired = {tuple(r["tokens"]): r for r in [*data["pairs"], data["warmup"]]}
    if any(paired[tokens] != row for tokens, row in archived_terminals().items()):
        raise ValueError("frozen B130 query or B128 warmup changed")
    archive = json.loads(B089.read_bytes())
    radii = archive["selected_ckks"]["radii"]
    for row in paired.values():
        if (
            len(row["gap_words"]) != 8
            or any(
                abs(g) > r << 40 for g, r in zip(row["gap_words"], radii, strict=True)
            )
            or any(
                len(side) != 8 or any(len(features) != 64 for features in side)
                for side in (row["u"], row["v"])
            )
            or len(row["real_target"]) != 64
            or any(not math.isfinite(x) for x in row["real_target"])
        ):
            raise ValueError("invalid terminal pair")
    return archive, paired


def plain_peak(archive, paired):
    fit = archive["selected_ckks"]
    peak = 0.0
    for pair in paired.values():
        gates = []
        for r, coefficients, word in zip(
            fit["radii"], fit["coefficients"], pair["gap_words"], strict=True
        ):
            x = word / (r * (1 << 40))
            a = b = 0.0
            for ck in reversed(coefficients[1:]):
                a, b = ck + (2 * x) * a - b, a
            gates.append(coefficients[0] + x * a - b)
        for j, ref in enumerate(pair["real_target"]):
            estimate = sum(
                (pair["u"][h][j] + pair["v"][h][j]) / (1 << 14)
                + gates[h] * (pair["u"][h][j] - pair["v"][h][j]) / (1 << 13)
                for h in range(8)
            )
            peak = max(peak, abs(estimate - ref))
    return peak


def assert_wire(data, label, bound, digests):
    if (
        data["name"] != label
        or not isinstance(data["bytes"], int)
        or data["bytes"] <= bound
        or not re.fullmatch(r"[0-9a-f]{64}", data["sha256"])
        or data["sha256"] in digests
    ):
        raise ValueError("detached wire receipt")
    digests.add(data["sha256"])


def verify(fixture, raw, binary):
    archive, pairs = verify_fixture(fixture)
    r = load(raw)
    offset = {"terminal": 12, "full": 0}[r["chain"]]
    params = archive["counterfactual_raw_cap_comparison"]
    if (
        r["schema"] != "mollu/batch-132/terminal-packed-attention/v1"
        or r["archive_sha256"] != digest(B089)
        or r["fixture_sha256"] != digest(fixture)
        or not re.fullmatch(r"[0-9a-f]{64}", r["binary_sha256"])
        or (binary is not None and r["binary_sha256"] != digest(binary))
        or r["source_sha256"] != {name: digest(SOURCE / name) for name in SOURCES}
        or (r["gomaxprocs"], r["gogc"], r["gomemlimit"]) != (2, "100", "2000MiB")
        or r["old_q_offset"] != offset
        or r["q"] != params["hypothetical_q_for_native"][offset:]
        or r["p"] != [params["ordinary_one_p"]]
        or r["level_relin"] != 19 - offset
        or r["level_rotation"] != 12 - offset
        or (r["degree"], r["slots"], r["target_log2_scale"]) != (32768, SLOTS, 34)
        or r["rotations"] != [2048, 4096, 8192]
        or r["galois_elements"] != [pow(5, k, 65536) for k in r["rotations"]]
    ):
        raise ValueError("detached terminal arithmetic or compiler")
    observations = {"single": [], "full32": []}
    digests, key_bytes = set(), []
    success = True
    for draw, block in enumerate(r["draws"]):
        runs = tuple(("single", (u,)) for u in SINGLES) + (("full32", ROSTER),)
        if draw == 1:
            runs = runs[::-1]
        if block["draw"] != draw:
            raise ValueError("wrong key block")
        assert_wire(block["keys"], "relin_and_three_galois", 0, digests)
        key_bytes.append(block["keys"]["bytes"])
        success &= block["warmup_pass"]
        for row, (mode, tokens) in zip(block["runs"], runs, strict=True):
            if (
                row["mode"] != mode
                or tuple(map(tuple, row["distinct_pairs"])) != tokens
                or any(
                    not nonnegative_integer(row[k], 1)
                    for k in (
                        "preparation_process_cpu_ns",
                        "preparation_wall_ns",
                        "online_process_cpu_ns",
                        "online_wall_ns",
                    )
                )
            ):
                raise ValueError("wrong measurement packet or timing fields")
            for level, output, label in zip(
                (19, 13, 12),
                row["prepared"],
                ("gap", "difference", "mean"),
                strict=True,
            ):
                assert_wire(
                    output, label, 2 * 32768 * 8 * (level - offset + 1) - 1, digests
                )
            if row["checked_slots"] == SLOTS:
                assert_wire(
                    row["output"],
                    "projected_features",
                    2 * 32768 * 8 * (13 - offset) - 1,
                    digests,
                )
                if (
                    row["output_level"],
                    row["output_degree"],
                    row["output_log2_scale"],
                ) != (12 - offset, 1, 34):
                    raise ValueError("wrong successful output metadata")
                stages = row["operations"]
                if (
                    sum(
                        s["method"] in ("mul_relin", "mul_raw") and "right_level" in s
                        for s in stages
                    )
                    != 14
                    or sum(s["method"] in ("mul_relin", "relin") for s in stages) != 12
                    or sum(s["method"] == "rescale" for s in stages) != 15
                ):
                    raise ValueError("actual stage schedule changed")
                errors = []
                for lane, witness in zip(range(32), row["lane_worst"], strict=True):
                    slot = witness["slot"]
                    if not 0 <= slot < SLOTS or slot % 32 != lane:
                        raise ValueError("witness is outside the claimed lane")
                    feature = (slot // 32) % 64
                    target = pairs[tokens[lane % len(tokens)]]["real_target"][feature]
                    error = math.hypot(
                        witness["decoded"][0] - target, witness["decoded"][1]
                    )
                    if not math.isclose(
                        error, witness["complex_error"], rel_tol=1e-13, abs_tol=1e-16
                    ):
                        raise ValueError("reported complex error detached from fixture")
                    errors.append(error)
                if not math.isclose(
                    row["max_complex_error"], max(errors), rel_tol=1e-13, abs_tol=1e-16
                ) or row["output_gate"] != (max(errors) <= GATE):
                    raise ValueError("incorrect output gate")
            elif row["output_gate"]:
                raise ValueError("output accepted without checking all slots")
            if bool(row.get("failure")) == row["output_gate"]:
                raise ValueError("output verdict and failure record disagree")
            success &= row["output_gate"]
            observations[mode].append((draw, row))
    if len(key_bytes) != 2 or len(set(key_bytes)) != 1 or success != r["output_gate"]:
        raise ValueError("incorrect key block count or global verdict")

    profiles = {}
    for mode, rows in observations.items():
        n = 1 if mode == "single" else 32
        medcpu = median(x["online_process_cpu_ns"] for _, x in rows)
        profiles[mode] = {
            "packets": len(rows),
            "distinct_queries_per_packet": n,
            "passed": sum(x["output_gate"] for _, x in rows),
            "maximum_complex_error": max(x["max_complex_error"] for _, x in rows),
            "median_online_process_cpu_ns": medcpu,
            "median_cpu_per_query_ns": medcpu / n,
            "median_online_wall_ns": median(x["online_wall_ns"] for _, x in rows),
            "median_preparation_process_cpu_ns": median(
                x["preparation_process_cpu_ns"] for _, x in rows
            ),
            "median_preparation_wall_ns": median(
                x["preparation_wall_ns"] for _, x in rows
            ),
            "median_online_allocated_bytes": median(
                x["online_allocated_bytes"] for _, x in rows
            ),
            "prepared_wire_bytes": sorted(
                {sum(y["bytes"] for y in x["prepared"]) for _, x in rows}
            ),
            "output_wire_bytes": sorted({x["output"]["bytes"] for _, x in rows}),
            "observations": [
                {
                    k: x[k]
                    for k in (
                        "distinct_pairs",
                        "output_gate",
                        "max_complex_error",
                        "preparation_process_cpu_ns",
                        "online_process_cpu_ns",
                        "online_wall_ns",
                    )
                }
                | {"draw": draw, "failure": x.get("failure")}
                for draw, x in rows
            ],
        }
    return {
        "schema": "mollu/batch-132/terminal-packed-attention-replay/v1",
        "raw_sha256": digest(raw),
        "fixture_sha256": digest(fixture),
        "parameter_chain": r["chain"],
        "q": r["q"],
        "p": r["p"],
        "qp_bit_length": math.prod(r["q"] + r["p"]).bit_length(),
        "plaintext_max_complex_error": plain_peak(archive, pairs),
        "serialized_key_bytes": key_bytes[0],
        "output_gate": success,
        "profiles": profiles,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="command", required=True)
    generate = modes.add_parser("generate")
    generate.add_argument("--checkpoint", type=Path, required=True)
    replay = modes.add_parser("replay")
    for argument in ("fixture", "raw"):
        replay.add_argument("--" + argument, type=Path, required=True)
    replay.add_argument("--binary", type=Path)
    replay.add_argument("--require-pass", action="store_true")
    args = parser.parse_args()
    if args.command == "generate":
        emit(make(args.checkpoint))
    else:
        report = verify(args.fixture, args.raw, args.binary)
        emit(report)
        if args.require_pass and not report["output_gate"]:
            raise SystemExit("terminal CKKS feature gate failed")


if __name__ == "__main__":
    main()
