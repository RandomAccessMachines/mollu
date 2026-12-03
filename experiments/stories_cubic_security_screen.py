"""Replay the cubic lookup's parameter inventory and bounded ordinary-LWE screen."""

import argparse
import contextlib
from dataclasses import dataclass
import hashlib
import io
import json
import math
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile

from experiments.lattice_security_external import ESTIMATOR_REVISION, THREAD_LIMITS, verify_checkout


ROOT = Path(__file__).resolve().parents[1]
BENCHMARKS = ROOT / "benchmarks"
TFHE_VERSION = "v0.6.2-0.20261130111809-1aaad14d98de"
TFHE_FILES = {
    "SECURITY.md": "45b38edcc73c42f58ee543fbeda956f998f1bba3815afea975dec5629e085194",
    "tfhe/params_list.go": "1ad822711724ba5130c6ad33c20de5b0cb39094c9ac50c3551b8b5fe1a7becc8",
    "tfhe/params.go": "62f22c1ecf755a8848cb1dc80cd53a26a53848b78b992ffef93416af3694b086",
    "tfhe/encryptor.go": "9276f77352ea5d78201c7fdcddb7d0e66c51e3fe27e6171723c6aecce29805cc",
    "tfhe/encryptor_key.go": "41faf3d58ac87134d77f356274e55c96523a9b2f88ec19817a417a8013649fc8",
    "tfhe/glwe_enc.go": "f642a295c26c16853bb1f9e4cb6062442432b2b433e116bc47ff8a8718e35216",
    "tfhe/lwe_enc.go": "61ddc06d3e5b04c05ad979a7e9bd29ebcb436fe1dff90dc8c722683000d8d644",
    "tfhe/fft_glwe_conv.go": "86a521c3951a49b353d2aa95d7a25aaa236487d936eb22b29b4ca241c67caca1",
    "tfhe/bootstrap_keygen.go": "be26d4ffbc721d7b9d15a95dade0336652d9697eb75ecbf29aa1bd9d1676d8c9",
    "tfhe/bootstrap_key_marshal.go": "c09998eb61c2e82f339d3ad3c0f040fcd671ad0f8a32515650d4999110c50f5a",
    "math/csprng/binary_sampler.go": "796d255b515abc0d7009be7dedce791e1fa9bd3d590de87522565ce56fa3b7a1",
    "math/csprng/gaussian_sampler.go": "1cd86167c4a0cd22fcdc07a83ec70f49d6d284a2fe27587c6c7ad15c0448aa11",
}

Q_BITS = 64
WORD_BYTES = 8
HEADS = 8
LANES = 4
COARSE_DEGREE = 1024
SHORT_DIM = 820
BLOCK_LEN = 4
STOCK_SHORT_SIGMA = float("0.00000251676160959795544987084234")
STOCK_GLWE_SIGMA = float("0.00000000000000022204460492503131")
RETUNED_SHORT_SIGMA = 2.0**-15
RETUNED_GLWE_SIGMA = 2.0**-50
ESTIMATOR_SECONDS = 8

# HE Security Guidelines Table 5.3, 128-bit reference, q = 2^64.
GUIDELINE_BINARY_SIGMA_LOG2_WORDS = {630: 50.5, 750: 47.4, 870: 44.3, 1024: 40.3, 2048: 13.7, 4096: 2.0}


@dataclass(frozen=True)
class Profile:
    name: str
    degree: int
    rank: int
    base_bits: int
    digits: int
    glwe_sigma: float = STOCK_GLWE_SIGMA
    short_sigma: float = STOCK_SHORT_SIGMA
    measured: bool = False
    short_dimension: int = SHORT_DIM
    block_length: int = BLOCK_LEN


PROFILES = (
    Profile("measured-direct", 1024, 1, 15, 2, measured=True),
    Profile("measured-direct-precision", 1024, 1, 12, 3, measured=True),
    Profile("measured-interleaved", 4096, 1, 15, 2, measured=True),
    Profile("measured-interleaved-precision", 4096, 1, 12, 3, measured=True),
    Profile("stock-noise-paired", 2048, 1, 15, 2),
    Profile("larger-ring-paired", 2048, 1, 15, 2, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA),
    Profile("larger-ring-paired-precision", 2048, 1, 12, 3, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA),
    Profile("two-choice-block-paired", 2048, 1, 15, 2, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA,
            short_dimension=630, block_length=2),
    Profile("two-choice-block-paired-precision", 2048, 1, 11, 3, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA,
            short_dimension=630, block_length=2),
    Profile("higher-rank-direct", 1024, 2, 15, 2, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA),
    Profile("higher-rank-direct-precision", 1024, 2, 12, 3, RETUNED_GLWE_SIGMA, RETUNED_SHORT_SIGMA),
    Profile("raised-noise-small-ring", 1024, 1, 15, 2, 2.0**-23, RETUNED_SHORT_SIGMA),
    Profile("raised-noise-small-ring-precision", 1024, 1, 12, 3, 2.0**-23, RETUNED_SHORT_SIGMA),
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sig(value):
    return float(format(value, ".9g"))


def blind_rotate_variances(profile, base_bits):
    """The three terms in the pinned EstimateBlindRotateStdDev, divided by q^2."""
    dimension = profile.rank * profile.degree
    expected_prefix_weight = profile.short_dimension / (profile.block_length + 1)
    expected_weight = expected_prefix_weight + (dimension - profile.short_dimension) / 2
    base = 1 << base_bits
    norm = profile.short_dimension * profile.digits * (profile.rank + 1) * profile.degree * base**2
    return {
        "decomposition": expected_prefix_weight * (expected_weight + 1) / (6 * base**(2 * profile.digits)),
        "glwe_encryption": norm * profile.glwe_sigma**2 / 6,
        "fft": norm * (expected_weight + 1) * 2.0**-106.6,
    }


def profile_screen(profile, raw_budget, ckks_words, smallest_lane_cap):
    dimension = profile.rank * profile.degree
    components = profile.rank + 1
    rotations = LANES * COARSE_DEGREE // profile.degree
    bank_rows = profile.short_dimension * components * profile.digits
    bank_words = bank_rows * components * profile.degree
    raw_bytes = bank_words * WORD_BYTES
    glwe_word_log = math.log2(profile.glwe_sigma) + Q_BITS
    guideline_log = GUIDELINE_BINARY_SIGMA_LOG2_WORDS[dimension]
    variance_terms = blind_rotate_variances(profile, profile.base_bits)
    stddev = math.sqrt(sum(variance_terms.values()))
    sweep = {
        bits: math.sqrt(sum(blind_rotate_variances(profile, bits).values()))
        for bits in range(2, min(18, Q_BITS // profile.digits) + 1)
    }
    recommended_base = min(sweep, key=sweep.get)
    return {
        "degree": profile.degree, "rank": profile.rank, "target_dimension": dimension,
        "measured_geometry": profile.measured, "base_bits": profile.base_bits, "digits": profile.digits,
        "normalized_short_sigma": profile.short_sigma, "normalized_glwe_sigma": profile.glwe_sigma,
        "short_sigma_in_coarse_steps": sig(2 * COARSE_DEGREE * profile.short_sigma),
        "glwe_sigma_log2_words": sig(glwe_word_log),
        "iid_binary_reference_sigma_log2_words": guideline_log,
        "glwe_reference_margin_log2": sig(glwe_word_log - guideline_log),
        "glwe_iid_binary_reference_gate": glwe_word_log >= guideline_log,
        "actual_joint_security": "unsupported",
        "short_dimension": profile.short_dimension, "categorical_block_length": profile.block_length,
        "prefix_cat_blocks": profile.short_dimension // profile.block_length,
        "expected_short_weight": profile.short_dimension / (profile.block_length + 1),
        "iid_binary_tail_bits": dimension - profile.short_dimension,
        "gadget_phase_multiplier_log2": [Q_BITS - profile.base_bits * d for d in range(1, profile.digits + 1)],
        "blind_rotate_glwe_rows": bank_rows, "raw_bank_bytes": raw_bytes,
        "serialized_bank_bytes": raw_bytes + 40,
        "remaining_raw_bridge_bytes": raw_budget - raw_bytes,
        "rotations_per_head": rotations, "extracted_dimension": dimension,
        "returned_raw_sample_words": HEADS * LANES * (dimension + 1),
        "eight_head_gadget_words": bank_words * rotations * HEADS,
        "words_over_ckks": sig(bank_words * rotations * HEADS / ckks_words),
        "blind_rotate_noise_model": {
            "variance_terms_normalized": {k: sig(v) for k, v in variance_terms.items()},
            "normalized_stddev": sig(stddev),
            "smallest_b099_lane_cap_in_modeled_stddevs": sig(smallest_lane_cap / stddev),
            "modeled_stddev_minimizing_base_bits": recommended_base,
            "modeled_stddev_at_minimum": sig(sweep[recommended_base]),
        },
    }


def coordinator_inputs():
    b089, b095, b097_raw, b097, b099 = (
        "batch-089-two-token-lut.json", "batch-095-factored-gap-control.json",
        "batch-097-interleaved-cubic-raw.json", "batch-097-interleaved-cubic-replay.json",
        "batch-099-cubic-joint-noise.json",
    )
    paths = [BENCHMARKS / path for path in (b089, b095, b097_raw, b097, b099)]
    fingerprints = {path.name: digest(path) for path in paths}
    native, ckks, measured, geometry, accuracy = [json.loads(path.read_bytes()) for path in paths]
    if geometry["receipt_sha256"] != fingerprints[b097_raw]:
        raise ValueError("B097 replay no longer matches its raw run")
    backend = ROOT / "experiments" / "quantized"
    for name in ("go.sum", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go"):
        path = backend / name
        fingerprint = digest(path)
        if measured["sources_sha256"][name] != fingerprint:
            raise ValueError(f"B097 source binding mismatch: {name}")
        fingerprints[str(path.relative_to(ROOT))] = fingerprint
    if TFHE_VERSION not in (backend / "go.sum").read_text():
        raise ValueError("B097 dependency pin mismatch")
    key_geometry = native["counterfactual_raw_cap_comparison"]
    native_caps = key_geometry["native_key_caps"]
    if ckks["input_q_level_after_gap_dot"] != 19 or native_caps != {
        "relinearization": 20, "rotation_8": 19, "rotation_16": 19, "rotation_32": 19,
    }:
        raise ValueError("B095 CKKS baseline changed")
    hybrid_caps = {k: 17 if k == "relinearization" else 16 for k in native_caps}
    ckks_degree = ckks["degree"]
    raw_budget = sum(
        2 * ckks_degree * WORD_BYTES * (
            (level + 1) * (level + 2) - (hybrid_caps[key] + 1) * (hybrid_caps[key] + 2)
        )
        for key, level in native_caps.items()
    )
    ckks_words = ckks["stock_odd_degree47"]["modeled_native_gadget_row_words"]
    lane_caps = accuracy["lane_caps_torus_words"]["future_1024-2"]
    return fingerprints, geometry, raw_budget, ckks_words, key_geometry["native_qp_product"], lane_caps


def check_stock_geometry(profiles, measured):
    expected = {
        (p["degree"], p["digits"]): p for p in profiles.values() if p["measured_geometry"]
    }
    seen = set()
    for arm in measured["arms"]:
        key = arm["degree"], arm["digits"]
        screen = expected[key]
        for run_name, screened_name in (
            ("serialized_key_bytes", "serialized_bank_bytes"), ("base_bits", "base_bits"),
            ("eight_head_gadget_word_proxy", "eight_head_gadget_words"),
        ):
            if arm[run_name] != screen[screened_name]:
                raise ValueError(f"B097 {key} {run_name} mismatch")
        seen.add(key)
    if seen != set(expected):
        raise ValueError("expected all four old measured profiles")


def model_queries():
    """All cases use iid binary secrets and independent scalar masks."""
    return {
        "ideal_short_stock": [SHORT_DIM, Q_BITS, STOCK_SHORT_SIGMA * (1 << Q_BITS), None],
        "ideal_short_retuned": [SHORT_DIM, Q_BITS, RETUNED_SHORT_SIGMA * (1 << Q_BITS), None],
        "ideal_short_630_retuned": [630, Q_BITS, RETUNED_SHORT_SIGMA * (1 << Q_BITS), None],
        "ideal_glwe_1024_known_messages": [1024, Q_BITS, STOCK_GLWE_SIGMA * (1 << Q_BITS), 3280],
        "ideal_glwe_1024_top_row_reduction": [1024, 49, STOCK_GLWE_SIGMA * (1 << Q_BITS), 1640],
        "ideal_glwe_2048_stock_known_messages": [2048, Q_BITS, STOCK_GLWE_SIGMA * (1 << Q_BITS), 3280],
        "ideal_glwe_2048_retuned_known_messages": [2048, Q_BITS, RETUNED_GLWE_SIGMA * (1 << Q_BITS), 3280],
    }


def run_proxy_worker(checkout, query):
    sys.path.insert(0, str(checkout))
    from estimator import LWE, ND, RC
    import scipy
    from sage.all import ZZ, log, oo
    from sage.version import version

    dimension, modulus_bits, sigma_words, rows = query
    parameters = LWE.Parameters(n=dimension, q=ZZ(1 << modulus_bits),
                               Xs=ND.Binary, Xe=ND.DiscreteGaussian(sigma_words),
                               m=oo if rows is None else rows)
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        cost = LWE.primal_usvp(parameters, red_cost_model=RC.MATZOV, red_shape_model="gsa")
    gates = cost["rop"]
    result = {
        "sage": version, "scipy": scipy.__version__, "python": platform.python_version(),
        "platform": platform.platform(), "raw_rop": str(gates),
        "status": "finished" if 0 < gates < oo else "no_finite_cost",
    }
    if result["status"] == "finished":
        result.update(log2_rop=round(float(log(gates, 2)), 3), beta=int(cost["beta"]), d=int(cost["d"]))
    return result


def estimator_estimates(checkout, sage_python, queries):
    verify_checkout(checkout)
    records = {}
    with tempfile.TemporaryDirectory(prefix="mollu-b104-sage-") as folder:
        for name, query in queries.items():
            command = [str(sage_python), "-B", "-m", "experiments.stories_cubic_security_screen",
                       "--worker", str(checkout), json.dumps(query)]
            environment = {**os.environ, **THREAD_LIMITS, "DOT_SAGE": folder, "PYTHONDONTWRITEBYTECODE": "1"}
            try:
                child = subprocess.run(command, cwd=ROOT, env=environment, text=True, capture_output=True,
                                       timeout=ESTIMATOR_SECONDS)
            except subprocess.TimeoutExpired:
                records[name] = {"status": "timeout"}
                continue
            if child.returncode:
                records[name] = {"status": "error", "returncode": child.returncode}
                print(child.stderr, file=sys.stderr)
                continue
            records[name] = json.loads(child.stdout)
    return records


def report(estimator=None, sage_python=None):
    hashes, measured, raw_budget, ckks_words, qp, lane_caps = coordinator_inputs()
    profiles = {profile.name: profile_screen(profile, raw_budget, ckks_words, min(lane_caps) / (1 << Q_BITS))
                for profile in PROFILES}
    check_stock_geometry(profiles, measured)
    queries = model_queries()
    result = {
        "schema": "mollu-batch-104-cubic-security-screen/v1",
        "input_sha256": hashes, "code_sha256": digest(Path(__file__)),
        "tfhe_module": TFHE_VERSION, "pinned_source_sha256": TFHE_FILES,
        "published_iid_binary_table_5_3_log_sigma": [
            [n, bits] for n, bits in GUIDELINE_BINARY_SIGMA_LOG2_WORDS.items()
        ],
        "short_distribution": {"dimension": SHORT_DIM, "block_length": BLOCK_LEN,
                               "blocks": SHORT_DIM // BLOCK_LEN, "uniform_choices_per_block": BLOCK_LEN + 1,
                               "mean": "1/5", "variance": "4/25", "same_block_covariance": "-1/25"},
        "ckks_control": {"modeled_gadget_words": ckks_words, "gross_raw_key_budget_bytes": raw_budget,
                         "native_qp_product": qp, "native_qp_log2": sig(math.log2(int(qp))),
                         "equal_security_or_measured_latency": "unestablished"},
        "profiles": profiles, "b099_future_torus_lane_caps": lane_caps,
        "ordinary_lwe_proxy": {
            "revision": ESTIMATOR_REVISION, "attack": "primal_usvp", "cost": "MATZOV", "shape": "GSA",
            "seconds_per_query": ESTIMATOR_SECONDS, "thread_limits": THREAD_LIMITS,
            "profile_columns": ["dimension", "modulus_bits", "sigma_words", "max_scalar_samples_or_unlimited"],
            "target_actual_categorical_or_joint_glwe": "unsupported",
            "queries": queries,
        },
    }
    if estimator is not None:
        result["ordinary_lwe_proxy"]["result"] = estimator_estimates(estimator, sage_python, queries)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", type=Path)
    parser.add_argument("--tfhe-module", type=Path)
    parser.add_argument("--estimator", type=Path)
    parser.add_argument("--sage-python", type=Path)
    parser.add_argument("--worker", nargs=2, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        print(json.dumps(run_proxy_worker(Path(args.worker[0]), json.loads(args.worker[1]))))
        return
    if (args.estimator is None) != (args.sage_python is None):
        parser.error("--estimator and --sage-python must be supplied together")
    if args.tfhe_module is not None:
        for name, expected in TFHE_FILES.items():
            if digest(args.tfhe_module / name) != expected:
                raise ValueError(f"pinned tfhe-go source mismatch: {name}")
    if args.estimator is not None:
        args.estimator = args.estimator.absolute()
        args.sage_python = args.sage_python.absolute()
    screen = report(args.estimator, args.sage_python)
    if args.verify:
        stored = json.loads(args.verify.read_bytes())
        if args.estimator is None:
            stored["ordinary_lwe_proxy"].pop("result", None)
        if stored != screen:
            raise ValueError("Batch 104 parameter screen differs")
        return
    print(json.dumps(screen, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
