"""Check the archived public CtS and native zero-mask scalar boundaries."""

from fractions import Fraction as F
from math import isclose

from experiments.execution_provenance import is_digest, strict_json
from experiments.replay_b282_fresh_scalar import bound_file, horner, peak, words


RAW = "benchmarks/batch-285-scalar-trace-raw.json"
RAW_HASH = "7585ed7937a4a117931890d70ac6260b005f7aa02f95c2522c812262bcf10ff4"
SOURCE = "f125330133d475321dc09d03d171676dd379b4db"
STAGES = ("input", "shift", "T2", "T4", "T8", "T16",
          "cosine", "angle1", "angle2", "angle3", "inverse")
LEVELS = (13, 13, 12, 11, 10, 9, 8, 7, 6, 5, 1)


def cosine_at(coefficients, x):
    t0, t1 = 1, x
    result = float(coefficients[0])
    for c in coefficients[1:]:
        result += float(c)*t1
        t0, t1 = t1, 2*x*t1-t0
    return result


def replay_profile(arm, source, scale, output, points, cosine, inverse, gate):
    assert (arm["q"], arm["p"]) == source
    assert (arm["input_scale"], arm["output_scale"]) == (2**scale, 2**output)
    assert "fresh" not in arm
    rlk = arm["rlk"]
    assert (rlk["rows"], rlk["q_level"], rlk["p_level"]) == (14, 13, 0)
    assert rlk["seeded_wire"]["native_bytes"] == 27527296
    assert rlk["expanded_coefficient_bytes"] == 14*15*2*16384*8
    assert is_digest(rlk["seeded_wire"]["sha256"])
    trace = arm["transparent"]
    assert trace["transparent"] and trace["stock_output_matches"]
    assert trace["status"] == "numerical_failure"
    stages = trace["stages"]
    assert set(stages) == set(STAGES)
    assert stages["angle3"]["scale_hex"] == f"0x1p+{scale}"
    assert stages["inverse"]["scale_hex"] == f"0x1p+{output}"
    nominal = [complex(p["input"]) for p in points]
    targets = [complex(p["target"]) for p in points]
    double = lambda x: 2*x*x-1
    operations = [lambda x: x, lambda x: x-1/72] + [double]*4 + [
        lambda x: cosine_at(cosine, x), double, double, double, lambda x: horner(inverse, x),
    ]
    actual = nominal
    shifted = None
    for name, level, compute in zip(STAGES, LEVELS, operations, strict=True):
        if name == "cosine":
            actual, nominal = shifted
        row = stages[name]
        assert row["q_level"] == level
        current = words(row["values"])
        local = peak(current, list(map(compute, actual)))
        nominal = list(map(compute, nominal))
        global_error = peak(current, nominal)
        # Go uses Clenshaw for cosine and big.Float for inverse. This
        # replay checks the resulting descriptive differences in binary64.
        assert isclose(local, row["local_error"], rel_tol=2e-10, abs_tol=2e-11), name
        assert isclose(global_error, row["nominal_error"], rel_tol=2e-10, abs_tol=2e-11), name
        actual = current
        if name == "shift":
            shifted = actual, nominal
    recorded = trace["max_error_to_inverse_rms"]
    assert isclose(peak(actual, targets), recorded, rel_tol=2e-12)
    assert recorded > gate
    return stages, recorded


def replay():
    raw = strict_json(bound_file(RAW, RAW_HASH))
    assert raw["schema"] == "mollu/b285-scalar-trace/v1" and raw["source_revision"] == SOURCE
    assert raw["status"] == "numerical_failure" and raw["gate"] == 5e-4
    assert is_digest(raw["binary_sha256"])
    bound_file("research/batches/285-scalar-trace-spec.md", raw["spec_sha256"])
    scout = strict_json(bound_file("benchmarks/batch-284-prime-scout.json", raw["b284_sha256"]))
    old = strict_json(bound_file("benchmarks/batch-282-fresh-scalar-raw.json", raw["b282_cases_sha256"]))
    stock = strict_json(bound_file("benchmarks/batch-268-stock-refresh-screen-raw.json", scout["stock_sha256"]))
    fits = strict_json(bound_file("benchmarks/batch-272-fused-inverse.json", scout["b272_sha256"]))
    cosine = list(map(F, stock["profiles"][47]["cos_exact_dyadic"][:29]))
    selected = next(f for f in fits["fits"] if f["degree"] == 15)
    inverse = [F(int(n), 2**40) for n in selected["quantized_monomial_numerators_in_2^-40"]]
    for name, q in [("control", old["q"]), ("candidate", scout["selected_q"])]:
        row = raw[name+"_public_cts"]
        assert row["passes"] and (row["factor_count"], row["diagonals"], row["q14"]) == (1, 16, q[14])
        assert 0 < row["q0_nonzero_coefficients"] and row["q0_max_abs_signed_coefficient"] < q[0]//2
        assert row["max_signed_coefficient_difference_to_control"] == int(name == "candidate")
    control, control_error = replay_profile(raw["control"], (old["q"], old["p"]), 20, 20,
                                             old["points"], cosine, inverse, raw["gate"])
    candidate, candidate_error = replay_profile(raw["candidate"], (scout["selected_q"], scout["p"]), 24, 33,
                                                 old["points"], cosine, inverse, raw["gate"])
    assert candidate["T16"]["local_error"] < 1e-8 < control["T16"]["local_error"]
    assert candidate["cosine"]["local_error"] > 0.01 and candidate_error < control_error
    print("B285 public gate and both rejected scalar traces reproduced")


if __name__ == "__main__":
    replay()
