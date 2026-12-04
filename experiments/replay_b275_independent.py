"""Independently replay B275 from binary64 observations and integer prepared dots."""

import base64
from decimal import Decimal as D, getcontext
from hashlib import sha256
import json
from pathlib import Path
import struct

from experiments.stories_b219_small_field_receiver import fixture_bytes


getcontext().prec = 90
ROOT = Path.cwd()
BENCH = ROOT / "benchmarks"


def pinned(path, digest):
    data = path.read_bytes()
    assert sha256(data).hexdigest() == digest
    return json.loads(data)


def words(item, fmt, count):
    data = base64.b64decode(item, validate=True)
    assert len(data) == count * struct.calcsize(fmt)
    return list(struct.iter_unpack(fmt, data))


def scale(tag):
    # Read arbitrary-precision hex as an integer and power of two.
    integer, frac_exp = tag[2:].split(".")
    frac, exp = frac_exp.split("p")
    return D(int(integer+frac, base=16)) * D(2)**(int(exp)-4*len(frac))


def direct_cheb(coeff, e):
    old, new = D(1), e
    result = coeff[0]
    for c in coeff[1:]:
        result += c * new
        old, new = new, 2*e*new-old
    return result


def reference_targets(roster, archive, expected):
    digest = sha256()
    gamma = [D.from_float(x) for x in archive["gamma"]]
    coeff = [D.from_float(x) for x in archive["chebyshev"]]
    fit = []
    model = []
    for prepared, pair in zip(roster, archive["pairs"], strict=True):
        assert pair["tokens"] == prepared["tokens"]
        high, low = prepared["gain"]
        operands = [65536*x+y for x, y in zip(high, low, strict=True)]
        residual = []
        for f, values in enumerate(prepared["differences"]):
            word = sum(x*y for x, y in zip(operands, values, strict=True))
            word += (prepared["mean"][f] << 16) + (prepared["skip_f13"][f] << 33)
            digest.update(struct.pack("<q", word))
            residual.append(D(word) / 2**46)
        chart = (sum(x*x for x in residual) + 64*D("0.00001") - 9) / 7
        gain = direct_cheb(coeff, chart)
        fit.append([g * gain * x for g, x in zip(gamma, residual, strict=True)])
        model.append([D.from_float(x) for x in pair["model_norm"]])
    assert digest.hexdigest() == expected
    return gamma, fit, model


def best_for_arm(tag, arm, gamma, fit, model, q):
    chart = arm["chart"]
    assert chart["metadata"]["level"] == 0 and chart["metadata"]["n"] == 8192
    parsed = scale(chart["metadata"]["scale_hex"])
    assert abs(parsed-tag) < tag / 2**126
    expected_q0_half = q // 2
    cs = [x for x, in words(chart["centered_coefficients_le"], "<q", 8192)]
    assert max(map(abs, cs)) <= expected_q0_half
    values = [D(cs[j]) / parsed for j in range(0, len(cs), 256)]
    assert max(map(abs, values)) <= 1
    gains = [8 / (9 + 7*e).sqrt() for e in values]
    assert all(v > 0 for v in gains)
    paired = arm["arm"] == "C"
    start, stop = (16, 16) if paired else (32, 0)
    state = arm["residual"]
    assert state["metadata"]["scale_hex"] == "0x1p+51" and state["metadata"]["level"] == 1
    physical = words(state["decoded"]["slot_components_le"], "<dd", 4096)
    result = {}
    for slack in (D(0), D(3)/25000):
        max_fit = [D(0), D(0)]
        max_model = [D(0), D(0)]
        for slot, (real, imag) in enumerate(physical):
            lane, feature = slot % start, slot // start % 64
            x, y = D.from_float(real), D.from_float(imag)
            assert x.is_finite() and y.is_finite()
            weights = [gamma[feature]*x, gamma[feature]*y]
            ideal_gains = [gains[lane], gains[lane+stop]]
            observed = [weight*gain for weight, gain in zip(weights, ideal_gains, strict=True)]
            radius = [abs(w)*slack for w in weights]
            for ref, dest, combine in ((fit, max_fit, sum), (model, max_model, max)):
                expected = [ref[lane][feature], ref[lane+stop][feature] if paired else D(0)]
                error = [abs(lhs-rhs) for lhs, rhs in zip(observed, expected, strict=True)]
                low = combine(max(D(0), e-r)**2 for e, r in zip(error, radius, strict=True))
                high = combine((e+r)**2 for e, r in zip(error, radius, strict=True))
                dest[:] = max(dest[0], low), max(dest[1], high)
        key = "0" if not slack else "3/25000"
        result[key] = {"fitted_complex": list(map(D.sqrt, max_fit)),
                       "model_component": list(map(D.sqrt, max_model))}
    return result


raw = pinned(BENCH / "batch-271-paid-scale-rms-raw.json", "1116c4badace5156ad4f0404739a9ec7b368f389cda5c0fe127f0609bc794d40")
archive = pinned(BENCH / "batch-170-residual-rms-fixture.json", "70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e")
witness = pinned(BENCH / "batch-275-rms-reference-join.json", "0e4aa8b959bce1a1f7b652c033f39e8aa7b07f77e9ebdba63f6b69ea4a68a0c5")
fixture = fixture_bytes()
assert sha256(fixture).hexdigest() == raw["fixture_sha256"]
gamma, fit, model = reference_targets(json.loads(fixture)["rows"], archive, raw["clear_f46_sha256"])
q0, q1, q2 = raw["q"]
k = q2//1024
nominal = 7 * (D(2**51*k)/q2)**2 * 2**19/q1
for observed, reported in zip(raw["blocks"], witness["draws"], strict=True):
    assert observed["draw"] == reported["draw"]
    for arm, other in zip(observed["arms"], reported["arms"], strict=True):
        assert arm["qualified"] and arm["arm"] == other["arm"]
        reference = best_for_arm(nominal, arm, gamma, fit, model, q0)
        for budget, values in reference.items():
            for gate, (lo, hi) in values.items():
                r = other["results"][budget][gate]
                a, b = (D(x)/10**12 for x in r["enclosure_in_1e-12"])
                assert r["decision"] == "bounded_pass"
                assert 0 <= lo-a < D("1.0000001e-12") and 0 <= b-hi < D("1.0000001e-12")
            print(observed["draw"], arm["arm"], budget, *(f"{v[-1]:.14e}" for v in values.values()))
