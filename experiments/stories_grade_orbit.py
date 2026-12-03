"""Check the grade-orbit bound for exact quantized first-layer outputs."""

import argparse
from hashlib import sha256
from itertools import permutations, product
import json
from math import log2
from pathlib import Path
import platform

import numpy as np

from experiments.capture_stories_ffn import (
    CHECKPOINT_HASH, CONFIG, FIELDS, SOURCE_HASH, SOURCE_REV, layer_weights, pinned,
)
from experiments.stories_first_layer_fit import energy, layer_zero, silu
from experiments.stories_terminal_table import prime64


BITS = 10
N, Q, T, ERROR = 32768, 12007342276609, 11057, 19
B077_WORDS = "d6bf1c8453bb2c6daa9c0668a2fdbb0aae9678c055e840f38e214c497d9f141d"
B054_TRACE = "f393f80f4588b33398637d77c68d483b1aaa43f7e1b0e763dde0b82444a2405e"


def signature(row, t):
    res = np.asarray(row, dtype=np.int64) % t
    mag = np.minimum(res, t-res)
    active = np.unique(mag[mag != 0])
    if not len(active):
        return tuple(mag)
    inv = np.array([pow(int(w), -1, t) for w in active], dtype=np.int64)
    normalized = (inv[:, None]*mag[None, :]) % t
    return min(map(tuple, np.sort(np.minimum(normalized, t-normalized), axis=1)))


def shifted(poly, exponent, t):
    out = [0]*len(poly)
    for i, val in enumerate(poly):
        quotient, mod = divmod(i + exponent, len(poly))
        out[mod] = (int(val) * (-1 if quotient % 2 else 1)) % t
    return out


def check_small():
    base, grades, t = 4, 4, 17
    n = base*grades
    table = [(j*j+2*j+5) % t for j in range(n)]
    totals = {"negacyclic_unit_monomials": 0, "signed_permutations": 0}
    for a in range(-n, 2*n):
        k, g = divmod(a, grades)
        representative = shifted(table, g, t)[::grades]
        for unit in (1, 2, 16):
            got = shifted([unit*z for z in table], a, t)[::grades]
            expect = [unit*z % t for z in shifted(representative, k, t)]
            if got != expect or signature(got, t) != signature(representative, t):
                raise ValueError("grade-orbit identity failed")
            totals["negacyclic_unit_monomials"] += 1
    z = [0, 2, 2, -6]
    for unit in range(1, t):
        want = [unit*6, unit*2, -unit*2, 0]
        if signature(want, t) != signature(z, t):
            raise ValueError("scalar and signed-permutation invariant failed")
        totals["signed_permutations"] += 1
    if signature(z, t) == signature([0, 2, 2, 2], t):
        raise ValueError("expected a distinct normalized signature")
    signatures = {row: signature(row, 5) for row in product(range(5), repeat=3)}
    for row, label in signatures.items():
        orbit = {tuple(unit*s*x % 5 for s, x in zip(signs, p))
                 for p in permutations(row) for signs in product((1, -1), repeat=3)
                 for unit in range(1, 5)}
        matching = {other for other, other_label in signatures.items() if other_label == label}
        if orbit != matching:
            raise ValueError("normalized signatures did not capture the complete finite orbit")
    totals["fully_enumerated_degree_three_orbits"] = 5**3
    return totals


def position_one(raw):
    d, _, layers, heads, kv_heads, vocab, _ = CONFIG
    head = d//heads
    kv = kv_heads*head
    blocks = np.frombuffer(raw, "<f4", offset=28).astype(np.float64)
    offset = vocab*d + layers*d
    wq = blocks[offset:offset+d*d].reshape(d, d)
    offset += layers*d*d
    wk = blocks[offset:offset+kv*d].reshape(kv, d)
    offset += layers*kv*d
    wv = blocks[offset:offset+kv*d].reshape(kv, d)
    offset += layers*kv*d
    wo = blocks[offset:offset+d*d].reshape(d, d)
    embedding, gamma_att, _, gamma_ffn = layer_zero(raw)
    x = embedding*gamma_att/np.sqrt(energy(embedding))[:, None]
    q = (x @ wq.T).reshape(vocab, heads, head)
    k = (x @ wk.T).reshape(vocab, kv_heads, head).repeat(heads//kv_heads, axis=1)
    v = (x @ wv.T).reshape(vocab, kv_heads, head).repeat(heads//kv_heads, axis=1)
    phase = np.exp(1j/10000**(np.arange(0, head, 2)/head))

    def paired(y):
        return y[..., ::2] + 1j*y[..., 1::2]

    # Position zero is public BOS, with unrotated K. The two terms
    # compare its key with the current token's position-one key.
    moved_q = paired(q)*phase
    moved_k = paired(k)*phase
    bos_k = paired(k[1])
    gap = ((moved_q*np.conj(bos_k)).real.sum(axis=-1) -
           (moved_q*np.conj(moved_k)).real.sum(axis=-1))/np.sqrt(head)
    share = (1/(1+np.exp(-gap)))[..., None]
    context = (share*v[1] + (1-share)*v).reshape(vocab, d)
    residual = embedding + context @ wo.T
    normalized = residual*gamma_ffn/np.sqrt(energy(residual))[:, None]
    raw_ffn, fields = layer_weights(raw)

    def weight(name):
        field = fields[name]
        count = int(np.prod(field["shape"]))
        return np.frombuffer(raw_ffn, "<f4", count, 4*field["offset"]).reshape(field["shape"]).astype(np.float64)

    gate, up = normalized @ weight("w1").T, normalized @ weight("w3").T
    ff = (silu(gate)*up) @ weight("w2").T
    return residual + ff, {"x": normalized, "g": gate, "u": up, "y": ff}, gap


def compare_c(path, stages):
    raw = path.read_bytes()
    manifest = json.loads(raw)
    trace, fields = manifest["trace"], manifest["fields"]
    source = manifest["source"]
    if (trace["sha256"] != B054_TRACE or trace["shape"] != [8, 64, 644] or fields != FIELDS or
            manifest["layer"] != 0 or manifest["checkpoint_header"] != list(CONFIG) or
            manifest["model"]["checkpoint_sha256"] != CHECKPOINT_HASH or
            source["revision"] != SOURCE_REV or source["sha256"] != SOURCE_HASH):
        raise ValueError("unexpected independent B054 sample")
    observations = np.frombuffer(pinned((path.parent/trace["file"]).read_bytes(), B054_TRACE, "B054 trace"),
                                 "<f4").reshape(trace["shape"])
    contexts = [record["token_ids"][:2] for record in manifest["prompts"]]
    if len(contexts) != 8 or any(len(pair) != 2 or pair[0] != 1 or not 0 <= pair[1] < 512 for pair in contexts):
        raise ValueError("the C sample must contain BOS-to-token transitions")
    current = [v for _, v in contexts]
    errors = {}
    for name, model in stages.items():
        start = fields[name]["offset"]
        stop = start + fields[name]["width"]
        error = float(np.max(np.abs(observations[:, 1, start:stop] - model[current])))
        if not np.isfinite(error) or error > 2e-6:
            raise ValueError(f"independent position-one C stage {name} missed the gate")
        errors[name] = error
    return {"manifest_sha256": sha256(raw).hexdigest(), "trace_sha256": B054_TRACE,
            "c_source_revision": SOURCE_REV, "c_source_sha256": SOURCE_HASH,
            "contexts": contexts, "distinct_current_tokens": len(set(current)), "max_abs_by_stage": errors}


def measure_orbits(words):
    if words.shape != (512, 64) or int(np.max(np.abs(words))) > T//2:
        raise ValueError("the table must be an unwrapped 512 by 64 signed record matrix")
    distinct = len({signature(row, T) for row in words})
    min_grades = 1 << (distinct-1).bit_length()
    return {"token_major_sha256": sha256(words.astype("<i2").tobytes()).hexdigest(),
            "exact_orbits_under_modular_scalar_and_signed_permutation": distinct,
            "maximum_integer_word": int(np.max(np.abs(words))), "min_power_of_two_grades": min_grades,
            "max_base_degree": N//min_grades}


def run(checkpoint, b077, trace):
    if not prime64(Q) or not prime64(T) or Q % (2*N) != 1:
        raise ValueError("unexpected split prime or table field")
    exact_checks = check_small()
    raw = pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "checkpoint")
    old_bytes = pinned(b077.read_bytes(), B077_WORDS, "B077 table")
    old = np.frombuffer(old_bytes, "<i2").reshape(64, 512)[:, ::-1].T.astype(np.int64)
    output, stages, gap = position_one(raw)
    if not np.isfinite(output).all():
        raise ValueError("nonfinite model output")
    scaled = output*(1 << BITS)
    current = np.rint(scaled).astype(np.int64)
    historical, continued = measure_orbits(old), measure_orbits(current)
    degree = continued["max_base_degree"]
    if continued["min_power_of_two_grades"] < 6:
        raise ValueError("the modeled four guaranteed zero-message grades are unavailable")
    candidates = 3**degree
    fraction_num, fraction_den = (candidates-1)*(2*ERROR+1)**4, Q**4
    sources = (Path(__file__), *(Path(__file__).with_name(file) for file in
                                ("capture_stories_ffn.py", "stories_first_layer_fit.py", "stories_terminal_table.py")))
    return {"schema": "mollu/batch-084/grade-orbits/v1",
            "source_sha256": {p.name: sha256(p.read_bytes()).hexdigest() for p in sources},
            "checkpoint_sha256": CHECKPOINT_HASH, "b077_payload_sha256": B077_WORDS,
            "system": platform.platform(), "python": platform.python_version(), "numpy": np.__version__,
            "degree": N, "word_quantization_scale": 1 << BITS, "table_field": T, "small_exact_checks": exact_checks,
            "position_zero_b077": historical, "position_one_public_bos": continued,
            "position_one_two_logit_gap_range": [float(gap.min()), float(gap.max())],
            "position_one_max_abs_rounding_error": float(np.max(np.abs(current/(1 << BITS)-output))),
            "position_one_min_distance_to_rounding_boundary_in_word_units": float(0.5-np.max(np.abs(current-scaled))),
            "pinned_c_checks": compare_c(trace, stages),
            "sample_model_for_keyless_grade_projection": {
                "q": Q, "error_coefficient_bound": ERROR, "independent_zero_message_grades": 4,
                "largest_ternary_search_candidate_count": str(candidates),
                "scalar_multiply_add_bound": str(4*degree*candidates),
                "log2_scalar_multiply_add_bound": log2(4*degree*candidates),
                "false_accept_union_numerator": str(fraction_num), "false_accept_union_denominator": str(fraction_den),
                "log2_false_accept_union_bound": log2(fraction_num)-log2(fraction_den),
            }}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--b077-table", type=Path, required=True)
    parser.add_argument("--b054-trace", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.checkpoint, args.b077_table, args.b054_trace), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
