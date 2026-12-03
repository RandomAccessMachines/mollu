"""Reproduce the higher-rank two-token screen without changing Batch 086."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import platform

import numpy as np

from experiments import stories_two_token_rank as baseline
from experiments.capture_stories_ffn import CHECKPOINT_HASH, pinned


RANKS = (128, 224, 255)
REFERENCE_MAXIMA = (0.004864102922485369, 0.00027848317686445255, 0.00001902676709041357)
SCHEMA = "mollu/batch-164/rank-plateau/v1"
DEFAULT_PROFILE = Path(__file__).resolve().parents[1] / "benchmarks/batch-082-first-layer-qualification.json"


def finite_errors(embedding, wo, values, gates, left, right):
    vocab, width = embedding.shape
    records = {rank: {"rank": rank, "maximum_abs": -1.0, "sum_squares": 0.0} for rank in RANKS}
    largest = {"clear_abs": -1.0}
    for start in range(0, vocab, 16):
        end = min(start + 16, vocab)
        difference = values[:, start:end, None, :] - values[:, None, :, :]
        gate = gates[:, start:end]

        def project(context):
            rows = np.ascontiguousarray(context.transpose(1, 2, 0, 3)).reshape(-1, width)
            return (rows @ wo.T).reshape(end - start, vocab, width)

        residual = project(values[:, None, :, :] + gate[..., None] * difference) + embedding[None]
        point = np.unravel_index(np.abs(residual).argmax(), residual.shape)
        magnitude = float(abs(residual[point]))
        if not math.isfinite(magnitude):
            raise ValueError("nonfinite clear reference")
        if magnitude > largest["clear_abs"]:
            largest = dict(clear_abs=magnitude, previous=int(point[0]) + start,
                           current=int(point[1]), feature=int(point[2]))
        for rank, record in records.items():
            error_gate = left[:, start:end, :rank] @ right[:, :, :rank].swapaxes(1, 2) - gate
            error = project(error_gate[..., None] * difference)
            point = np.unravel_index(np.abs(error).argmax(), error.shape)
            magnitude = float(abs(error[point]))
            if not math.isfinite(magnitude):
                raise ValueError(f"nonfinite projected error at rank {rank}")
            if magnitude > record["maximum_abs"]:
                record.update(maximum_abs=magnitude, worst_coordinate=[int(point[0]) + start,
                                                                       int(point[1]), int(point[2])])
            record["sum_squares"] += float(np.sum(error * error))
    for record in records.values():
        record["rms"] = math.sqrt(record.pop("sum_squares") / (vocab * vocab * width))
        record["passes_finite_gate"] = record["maximum_abs"] <= baseline.ACCURACY
    return records, largest


def direct_field_counts(profile, threshold, *, nonnegative=False):
    # Products are odd, so T > 2 ceil(M/2) and T > M are equivalent.
    bound = (threshold + 1) // 2 if nonnegative else threshold
    q, p = profile["q"], profile["p"]
    sizing = baseline.modulus_sizing(bound, q[0], set(q + p))
    return {kind: sizing[kind]["count"] for kind in ("matched_q0", "61_bit_limb_ceiling")}


def quantization(record, embedding, wo, values, left, right, point, profile):
    rank = record["rank"]
    if not record["passes_finite_gate"]:
        return None
    left, right = left[:, :, :rank], right[:, :, :rank]
    approximation = Fraction(record["maximum_abs"])
    exponents = baseline.fixed_point_exponents(embedding, wo, values, left, right, baseline.ACCURACY - approximation)
    if exponents is None:
        raise ValueError(f"no ideal fixed-point profile survived at rank {rank}")
    total_error = approximation + Fraction(*map(int, exponents["quantization_abs_upper_bound"]))
    if total_error > baseline.ACCURACY:
        raise ValueError(f"combined gate missed at rank {rank}")
    witness = baseline.exact_output_witness(point, embedding, wo, values, left, right, exponents["exponents"])
    if (witness["max_context_word"] > exponents["context_abs_word_upper_bound"]
            or witness["max_residual_word"] > exponents["residual_abs_word_upper_bound"]):
        raise ValueError(f"bound missed at rank {rank}")
    residual_fields = direct_field_counts(profile, witness["max_residual_word"])
    energy_fields = direct_field_counts(profile, witness["energy_word"], nonnegative=True)
    energy_upper = embedding.shape[1] * exponents["residual_abs_word_upper_bound"]**2
    for key in ("max_context_word", "max_residual_word", "energy_word"):
        witness[key] = str(witness[key])
    return {**exponents, "combined_finite_value": float(total_error), "witness": witness,
            "minimum_fields_at_witness": {"residual": residual_fields, "nonnegative_energy": energy_fields},
            "nonnegative_energy_upper": str(energy_upper),
            "fields_for_nonnegative_energy_upper": direct_field_counts(profile, energy_upper, nonnegative=True)}


def source_hashes():
    return {p.name: sha256(p.read_bytes()).hexdigest() for p in (Path(__file__), Path(baseline.__file__))}


def run(checkpoint, qualifier):
    threads = {name: os.environ.get(name) for name in baseline.THREAD_VARIABLES}
    if any(value != "1" for value in threads.values()):
        raise ValueError("set OpenBLAS, OpenMP, and Accelerate worker limits to one")
    profile_bytes = qualifier.read_bytes()
    profile = json.loads(profile_bytes)
    if profile["ring_degree"] != baseline.RING_DEGREE or any(type(p) is not int for p in profile["q"] + profile["p"]):
        raise ValueError("baseline needs its realized prime list")
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "checkpoint")
    embedding, wo, values, gates, _ = baseline.model(raw)
    u, singular, vh = np.linalg.svd(gates, full_matrices=False)
    root = np.sqrt(singular[:, None, :RANKS[-1]])
    left = u[:, :, :RANKS[-1]] * root
    right = vh[:, :RANKS[-1], :].swapaxes(1, 2) * root
    observations, point = finite_errors(embedding, wo, values, gates, left, right)
    for rank, record in observations.items():
        record["ideal_fixed_point"] = quantization(record, embedding, wo, values, left, right, point, profile)
        record["packing"] = baseline.packing_costs(rank, None)
    return {"schema": SCHEMA, "checkpoint_sha256": CHECKPOINT_HASH,
            "b082_profile_sha256": sha256(profile_bytes).hexdigest(), "q0": profile["q"][0],
            "source_sha256": source_hashes(),
            "platform": platform.platform(), "python": platform.python_version(), "numpy": np.__version__,
            "thread_limits": threads, "values_checked_per_rank": int(gates.shape[1] * gates.shape[2] * embedding.shape[1]),
            "largest_clear_residual": point, "ranks": list(observations.values())}


def verify(receipt, qualifier):
    profile_bytes = qualifier.read_bytes()
    profile = json.loads(profile_bytes)
    if (receipt["schema"] != SCHEMA or receipt["checkpoint_sha256"] != CHECKPOINT_HASH
            or receipt["b082_profile_sha256"] != sha256(profile_bytes).hexdigest() or receipt["source_sha256"] != source_hashes()
            or receipt["q0"] != profile["q"][0] or receipt["values_checked_per_rank"] != 512**2 * 64):
        raise ValueError("rank receipt binding mismatch")
    for record, rank, reference, scales in zip(receipt["ranks"], RANKS, REFERENCE_MAXIMA,
                                               (None, [20, 20, 23], [19, 19, 22]), strict=True):
        error = record["maximum_abs"]
        passed = math.isfinite(error) and 0 <= error <= baseline.ACCURACY
        if (record["rank"] != rank or not math.isclose(error, reference, rel_tol=0, abs_tol=5e-12)
                or not 0 <= record["rms"] <= error
                or record["passes_finite_gate"] != passed or passed != (scales is not None)
                or record["packing"] != baseline.packing_costs(rank, None)):
            raise ValueError(f"finite or packing mismatch at rank {rank}")
        model = record["ideal_fixed_point"]
        if not passed:
            if model is not None:
                raise ValueError("fixed-point eligibility attached to a failed fit")
            continue
        bound = Fraction(*map(int, model["quantization_abs_upper_bound"]))
        witness = model["witness"]
        residual, energy = int(witness["max_residual_word"]), int(witness["energy_word"])
        residual_upper = model["residual_abs_word_upper_bound"]
        energy_upper = 64 * residual_upper**2
        if (model["exponents"] != scales or model["output_total_exponent"] != sum(scales) or bound <= 0
                or Fraction(error) + bound > baseline.ACCURACY
                or model["combined_finite_value"] != float(Fraction(error) + bound)
                or not 1 << 61 <= 2 * abs(int(witness["feature_word"])) <= 2 * residual <= 2 * residual_upper
                or not 1 << 122 <= energy <= energy_upper or int(model["nonnegative_energy_upper"]) != energy_upper):
            raise ValueError(f"fixed-point or witness mismatch at rank {rank}")
        expected_counts = {"residual": direct_field_counts(profile, residual),
                           "nonnegative_energy": direct_field_counts(profile, energy, nonnegative=True)}
        if (model["minimum_fields_at_witness"] != expected_counts
                or model["fields_for_nonnegative_energy_upper"] != direct_field_counts(profile, energy_upper, nonnegative=True)):
            raise ValueError(f"CRT capacity mismatch at rank {rank}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--checkpoint", type=Path)
    action.add_argument("--verify", type=Path, help="check the archived decisions and exact capacity witnesses")
    parser.add_argument("--b082-qualification", type=Path, default=DEFAULT_PROFILE)
    args = parser.parse_args()
    if args.verify:
        verify(json.loads(args.verify.read_bytes()), args.b082_qualification)
    else:
        receipt = run(args.checkpoint, args.b082_qualification)
        verify(receipt, args.b082_qualification)
        print(json.dumps(receipt, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
