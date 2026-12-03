"""Exact quadratic and fully split modular screens for the prepared Stories reply."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import isqrt
from pathlib import Path

from experiments.execution_provenance import file_sha256, require, strict_json
from experiments.projected_trace_storage_screen import prime64
from experiments.stories_b219_small_field_receiver import GATE, fixture_bytes


ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "benchmarks"
SPEC = ROOT / "research/batches/248-quadratic-prepared-spec.md"
ARCHIVE = BENCH / "batch-248-quadratic-prepared.json"
N, CKKS_Q = 16384, 36028797017456641
MODES = {"quadratic": (4, -1), "fully_split": (8, 1)}
BITS = range(9, 14)
ERROR_LIMIT, VARIANCE_LIMIT, TAIL_EXPONENT = 19, 16, 39
CKPT = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
FIXTURE = "17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"


def centered(x, modulus):
    half = modulus // 2
    return (x+half) % modulus-half


def first_prime(floor, period, residue, ceiling=(1 << 64)-1):
    candidate = floor+(residue-floor) % period
    while candidate <= ceiling:
        if prime64(candidate):
            return candidate
        candidate += period
    return None


def round_down_bits(x, bits):
    return round(Fraction(x, 1 << bits))


def features(rows):
    for row in rows:
        gain = [h*(1 << 16)+l for h, l in zip(*row["gain"], strict=True)]
        for f, differences in enumerate(row["differences"]):
            mean_skip = row["mean"][f]+(row["skip_f13"][f] << 17)
            target = Fraction(row["projection_target"][f])+Fraction(row["skip_target"][f])
            yield row["tokens"], f, gain, differences, mean_skip, target


def clear_case(data, mode, fg, fd, collect=False):
    slots, sign = MODES[mode]
    output_bits = fg+fd
    peak_real, peak_imag = 0, 0
    payloads = [[], [], [], []]
    max_error, worst = Fraction(-1), None
    for tokens, f, g, d, mean, target in data:
        g = [round_down_bits(x, 33-fg) for x in g]
        d = [round_down_bits(x, 13-fd) for x in d]
        share = round_down_bits(mean, 30-output_bits+slots.bit_length()-1)
        a, b = ([(x, y) for x, y in zip(g[:4], g[4:], strict=True)],
                [(x, -y) for x, y in zip(d[:4], d[4:], strict=True)]) if sign == -1 else (
                    [(x, 0) for x in g], [(x, 0) for x in d])
        products = [(x*u-y*v+share, x*v+y*u) for (x, y), (u, v) in zip(a, b, strict=True)]
        peak_real = max(peak_real, *(abs(re) for re, _ in products))
        peak_imag = max(peak_imag, *(abs(im) for _, im in products))
        numerator = sum(re for re, _ in products)
        error = abs(Fraction(numerator, 1 << output_bits)-target)
        if error > max_error:
            max_error, worst = error, {"tokens": tokens, "feature": f, "calculated_numerator": numerator}
        if collect:
            for payload, words in zip(payloads, (a, b, [(share, 0)]*slots, products), strict=True):
                payload.extend(words)
    t = first_prime(2*peak_real+1, 2*N, sign) if max_error <= GATE else None
    return {"gain_fraction_bits": fg, "difference_fraction_bits": fd, "partial_fraction_bits": output_bits,
            "passed": max_error <= GATE, "first_capacity_prime": t, "peak_absolute_partial_real": peak_real,
            "peak_absolute_partial_imaginary": peak_imag, "max_error": str(max_error), "worst": worst}, payloads


def multiply(a, b, t):
    x, y = a
    u, v = b
    return (x*u-y*v) % t, (x*v+y*u) % t


def power(value, exponent, t):
    out = 1, 0
    while exponent:
        if exponent & 1:
            out = multiply(out, value, t)
        value = multiply(value, value, t)
        exponent >>= 1
    return out


def psi(n, t, sign):
    for a in range(2, t):
        if sign == -1:
            root = power((a, 1), (t*t-1)//(2*n), t)
        else:
            root = pow(a, (t-1)//(2*n), t), 0
        if power(root, n, t) == (t-1, 0):
            return root
    raise ValueError("missing primitive root")


class Codec:
    def __init__(self, n, t, sign):
        require(t % (2*n) == sign % (2*n), "required factor degree")
        self.n, self.t, self.sign = n, t, sign
        self.psi = psi(n, t, sign)
        if sign == -1:
            require(t % 4 == 3 and power(self.psi, t, t) == (self.psi[0], -self.psi[1] % t), "Frobenius pairing")
        root = (1, 0)
        self.powers = []
        for _ in range(2*n):
            self.powers.append(root)
            root = multiply(root, self.psi, t)
        bits = (n-1).bit_length()
        self.reversed = [int(f"{a:0{bits}b}"[::-1], 2) for a in range(n)]

    def ntt(self, values, step):
        t, n = self.t, self.n
        work = [values[i] for i in self.reversed]
        span = 2
        while span <= n:
            half = span//2
            twiddles = [self.powers[step*j*(2*n//span) % (2*n)] for j in range(half)]
            for start in range(0, n, span):
                for j, root in enumerate(twiddles):
                    k = start+j
                    u, v = work[k]
                    x, y = multiply(work[k+half], root, t)
                    work[k], work[k+half] = ((u+x) % t, (v+y) % t), ((u-x) % t, (v-y) % t)
            span *= 2
        return work

    def evaluate(self, coefficients):
        twisted = [((word*x) % self.t, (word*y) % self.t)
                   for word, (x, y) in zip(coefficients, self.powers[:self.n], strict=True)]
        result = self.ntt(twisted, 1)
        return result[:self.n//2] if self.sign == -1 else result

    def encode(self, slots):
        t, n = self.t, self.n
        values = [(a % t, b % t) for a, b in slots]
        if self.sign == -1:
            values.extend((a, (-b) % t) for a, b in values[::-1])
        inv = pow(n, -1, t)
        output = []
        for j, value in enumerate(self.ntt(values, -1)):
            a, b = multiply(value, self.powers[-j], t)
            require(b == 0, "coefficients must lie in the base field")
            output.append(centered(a*inv, t))
        return output


def product_exact(a, b, mean):
    """Balanced Kronecker substitution, then the signed X^N = -1 fold."""
    n = len(a)
    bound = n*max(map(abs, a))*max(map(abs, b))
    digits = (bound.bit_length()+1+7)//8 or 1
    half = 1 << (8*digits-1)

    def integer(poly):
        positive = int.from_bytes(b"".join(max(0, x).to_bytes(digits, "little") for x in poly), "little")
        negative = int.from_bytes(b"".join(max(0, -x).to_bytes(digits, "little") for x in poly), "little")
        return positive-negative

    offset = int.from_bytes(half.to_bytes(digits, "little")*(2*n), "little")
    words = (integer(a)*integer(b)+offset).to_bytes(2*n*digits, "little")

    def unsigned(index):
        start = index*digits
        return int.from_bytes(words[start:start+digits], "little")

    return [unsigned(i)-unsigned(i+n)+m for i, m in enumerate(mean)]


def toy():
    codec = Codec(8, 31, -1)
    a, b, m = [[(1, 2), (3, -4), (-8, 5), (0, 7)], [(-3, 4), (2, 5), (4, 1), (3, 0)], [(4, 0)]*4]
    aa, bb, mm = (codec.encode(value) for value in (a, b, m))
    n, t = codec.n, codec.t
    reference = [x+sum((1 if i <= k else -1)*v*bb[(k-i) % n] for i, v in enumerate(aa)) for k, x in enumerate(mm)]
    require(reference == product_exact(aa, bb, mm), "independent signed coefficient product")
    result = []
    for root in codec.powers[1:n:2]:
        word = (0, 0)
        for value in reversed(reference):
            x, y = multiply(word, root, t)
            word = (x+value) % t, y
        result.append(word)
    want = [((x*u-y*v+4) % t, (x*v+y*u) % t) for (x, y), (u, v) in zip(a, b, strict=True)]
    require(result == want == codec.evaluate(reference), "direct ring evaluation and degree-two lanes")
    return {"n": n, "t": t, "primitive_root": codec.psi, "a": aa, "b": bb, "mean": mm,
            "integer_tensor": reference, "extension_words": result}


def phase_report(a, b, clean, t):
    # At fixed output k every pair uses a distinct index in each input error array.
    peak = max(map(abs, clean))
    l1 = sum(map(abs, a))+sum(map(abs, b))
    l2sq = sum(x*x for x in a)+sum(x*x for x in b)
    deterministic = peak+t*ERROR_LIMIT*(l1+1)+t*t*N*ERROR_LIMIT**2
    variance = t*t*VARIANCE_LIMIT*(l2sq+1)+t**4*N*VARIANCE_LIMIT**2
    term = t*ERROR_LIMIT*(max(map(abs, a))+max(map(abs, b)))+t*t*ERROR_LIMIT**2

    # Solve 3r² >= exponent*(6 V+2 B r) with an outward integer endpoint.
    alpha, beta = 2*term*TAIL_EXPONENT, 6*variance*TAIL_EXPONENT
    radius = (alpha+isqrt(alpha*alpha+12*beta))//6
    while 3*radius*radius < alpha*radius+beta:
        radius += 1
    q_bernstein = 2*(peak+radius)+1
    q_deterministic = 2*deterministic+1
    same_width = (1 << CKKS_Q.bit_length())-1
    return {"clean_peak": peak, "input_polynomial_l1_sum": l1, "input_polynomial_squared_l2_sum": l2sq,
            "independent_coefficient_variance_ceiling": variance, "one_summand_ceiling": term,
            "symbolic_bernstein_noise_radius": radius, "bernstein_exponent": TAIL_EXPONENT,
            "deterministic_abs_decoder_argument_ceiling": deterministic,
            "deterministic_minimum_integer_q": q_deterministic, "bernstein_minimum_integer_q": q_bernstein,
            "deterministic_geometry_min_q_bits": q_deterministic.bit_length(),
            "bernstein_geometry_min_q_bits": q_bernstein.bit_length(),
            "first_bernstein_ntt_q_no_wider_than_ckks": first_prime(q_bernstein, 2*N, 1, same_width),
            "first_deterministic_ntt_q_no_wider_than_ckks": first_prime(q_deterministic, 2*N, 1, same_width)}


def select_unit_corner(gain, value, clean, t):
    """Select the attained signed error corner at coefficient zero on the pinned q."""
    e_gain, e_value = [0]*N, [0]*N
    delta = 0
    for i, a in enumerate(gain):
        j = -i % N
        sign = -1 if i else 1
        term, u, v = max((sign*(t*(a*v+value[j]*u)+t*t*u*v), u, v)
                         for u in (-1, 1) for v in (-1, 1))
        e_gain[i], e_value[j] = u, v
        delta += term
    before = clean[0]+delta
    code = centered(before, CKKS_Q)
    require(before % t != code % t, "exact deterministic boundary witness at B247 q")
    witness = {"coefficient": 0, "mean_error": 0,
               "gain_value_error_sha256": [sha256(bytes(x+1 for x in e)).hexdigest() for e in (e_gain, e_value)],
               "unwrapped_decoder_argument": before, "removed_q_carry": (before-code)//CKKS_Q,
               "expected_field_word": before % t, "observed_field_word": code % t}
    return e_gain, e_value, witness


def corner_release(codec, a, b, mean, clean, output_bits, slots, data):
    t = codec.t
    e_gain, e_value, witness = select_unit_corner(a, b, clean, t)
    a_noisy = [x+t*e for x, e in zip(a, e_gain, strict=True)]
    b_noisy = [x+t*e for x, e in zip(b, e_value, strict=True)]
    unwrapped = product_exact(a_noisy, b_noisy, mean)
    require(unwrapped[0] == witness["unwrapped_decoder_argument"], "independent attained corner convolution")
    wrapped = [centered(x, CKKS_Q) for x in unwrapped]
    residues = codec.evaluate(wrapped)
    real = [centered(x, t) for x, _ in residues]
    errors = [abs(Fraction(sum(real[i*slots:(i+1)*slots]), 1 << output_bits)-row[-1]) for i, row in enumerate(data)]
    peak = max(errors)
    require(peak > GATE, "unit coefficient error corner reaches the actual real release")
    return {**witness, "coefficients_requiring_centering": sum(x != y for x, y in zip(unwrapped, wrapped, strict=True)),
            "max_absolute_released_error": str(peak), "real_score_gate_failures": sum(x > GATE for x in errors)}


def full_ring(case, mode, data):
    selected, payloads = clear_case(data, mode, case["gain_fraction_bits"], case["difference_fraction_bits"], collect=True)
    require(selected == case, "frozen quantizer selection")
    g, d, c, products = payloads
    t, (slots, sign) = case["first_capacity_prime"], MODES[mode]
    codec = Codec(N, t, sign)
    a, b, mean = [codec.encode(p) for p in (g, d, c)]
    for original, coefficients in zip((g, d, c), (a, b, mean), strict=True):
        require(codec.evaluate(coefficients) == [(x % t, y % t) for x, y in original], "all full-ring request words")
    clean = product_exact(a, b, mean)
    result = codec.evaluate(clean)
    require(result == [(x % t, y % t) for x, y in products], "all ideal tensor residues")
    require(all(centered(x, t) == candidate for (x, _), (candidate, _) in zip(result, products, strict=True)),
            "every emitted real slot has centered signed capacity")
    guard = phase_report(a, b, clean, t)
    q = guard["first_bernstein_ntt_q_no_wider_than_ckks"]
    residue_digest = sha256(b"".join(x.to_bytes(4, "little")+y.to_bytes(4, "little") for x, y in result)).hexdigest()
    return {"field": t, "primitive_root": codec.psi, "verified_real_and_imaginary_slot_pairs": len(result),
            "tensor_canonical_residue_sha256": residue_digest, "phase": guard,
            "pinned_q_unit_box_witness": corner_release(codec, a, b, mean, clean, case["partial_fraction_bits"], slots, data),
            "imaginary_slots_outside_centered_interval": sum(abs(y) > t//2 for _, y in products),
            "unsigned_64bit_coefficients_bytes": 9*N*8,
            "tight_coefficients_bytes_under_bernstein": 9*N*q.bit_length()//8 if q else None,
            "qualification": "candidate_for_native_phase_test" if q and q.bit_length() < CKKS_Q.bit_length()
            else "no_strict_wire_win_under_model"}


def replay():
    witness = toy()
    source = fixture_bytes()
    named_inputs = [BENCH / f"batch-{name}.json" for name in
                    ("132-terminal-packed-attention-fixture", "154-projection-fixture", "170-residual-rms-fixture")]
    require(sha256(source).hexdigest() == FIXTURE
            and all(strict_json(p.read_bytes())["checkpoint_sha256"] == CKPT for p in named_inputs), "pinned B219 checkpoint")
    data = list(features(strict_json(source)["rows"]))
    require(len(data) == 32*64, "complete prepared roster")
    arms = {}
    for mode in MODES:
        catalog = [clear_case(data, mode, g, d)[0] for g in BITS for d in BITS]
        qualifying = [row for row in catalog if row["passed"]]
        selected = min(qualifying, key=lambda r: (r["first_capacity_prime"], r["partial_fraction_bits"], r["gain_fraction_bits"],
                                                 r["difference_fraction_bits"]))
        missed = [row for row in catalog if not row["passed"]]
        arms[mode] = {"catalog": catalog, "selected": selected, "full_ring": full_ring(selected, mode, data),
                      "count_passing": len(qualifying), "closest_gate_miss": min(missed, key=lambda r: Fraction(r["max_error"]))
                      if missed else None}
    sources = [Path(__file__).resolve(), SPEC, *named_inputs]
    return {"schema": "mollu/batch-248/quadratic-prepared-exact/v1", "n": N, "score_features": len(data),
            "model_gate": str(GATE), "checkpoint_sha256": CKPT, "fixture_sha256": FIXTURE,
            "source_sha256": {str(p.relative_to(ROOT)): file_sha256(p) for p in sources}, "toy": witness, "arms": arms,
            "b247_ckks_q": CKKS_Q, "q_bits": CKKS_Q.bit_length(), "request_coefficient_vectors": 6,
            "reply_coefficient_vectors": 3, "tight_b247_coefficient_bytes": 9*N*CKKS_Q.bit_length()//8,
            "evaluation_keys": 0, "rotations": 0, "unrelinearized_online_tensors": 1,
            "conditional_per_reply_failure_log2_upper_bound": -40}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    report = json.dumps(replay(), sort_keys=True, indent=2, allow_nan=False)+"\n"
    if args.verify:
        require(report == ARCHIVE.read_text(), "deterministic B248 receipt")
    else:
        print(report, end="")


if __name__ == "__main__":
    main()
