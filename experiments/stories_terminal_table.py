"""Replay the public first-layer terminal coefficient table and modulus bounds."""

import argparse
from hashlib import sha256
import json
from pathlib import Path
import platform
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

from experiments.capture_stories_ffn import (
    C_CAPTURE, C_FLAGS, CHECKPOINT_HASH, SOURCE_HASH, layer_weights, pinned,
)
from experiments.stories_ffn_single_query_replay import FIXTURE
from experiments.stories_first_layer_fit import energy, layer_zero, silu


def prime64(n):
    """Use the deterministic seven-witness Miller–Rabin roster for uint64."""
    if n <= 1 or n % 2 == 0:
        return n == 2
    if n >= 2**64:
        raise ValueError("prime argument exceeds witness range")
    exponent = n - 1
    squarings = 0
    while exponent % 2 == 0:
        exponent //= 2
        squarings += 1
    for base in (2, 325, 9375, 28178, 450775, 9780504, 1795265022):
        if base % n == 0:
            continue
        power = pow(base, exponent, n)
        if power in (1, n - 1):
            continue
        for _ in range(squarings - 1):
            power = power*power % n
            if power == n - 1:
                break
        else:
            return False
    return True


def next_ntt(bound, degree):
    step = 2*degree
    prime = 1 + ((bound - 1)//step + 1)*step
    while not prime64(prime):
        prime += step
    return prime


def center(x, modulus):
    return (x + modulus//2) % modulus - modulus//2


def monomial(poly, exponent):
    quotient, shift = divmod(exponent, len(poly))
    out = np.roll(poly, shift)
    out[:shift] *= -1
    return out if quotient % 2 == 0 else -out


def first_layer(raw, fixture):
    data, fields = layer_weights(raw)
    w1, w2, w3 = (np.frombuffer(data, "<f4", count=int(np.prod(fields[name]["shape"])),
                               offset=4*fields[name]["offset"]).reshape(fields[name]["shape"])
                  for name in ("w1", "w2", "w3"))
    emb, gamma_att, attention, gamma_ffn = layer_zero(raw)
    normalized_att = emb*gamma_att / np.sqrt(energy(emb))[:, None]
    residual = emb + normalized_att @ attention.T
    normalized = residual*gamma_ffn / np.sqrt(energy(residual))[:, None]
    bos_error = float(np.max(np.abs(normalized[1] - fixture["inputs"][0])))
    if not np.isfinite(normalized).all() or bos_error > 1e-6:
        raise ValueError("unexpected first-layer BOS input")
    return residual + (silu(normalized @ w1.T)*(normalized @ w3.T)) @ w2.T, bos_error


def wrap_check(words, table, error_bound, q, t, scale):
    vocab, _ = words.shape
    token, feature = map(int, np.unravel_index(np.argmax(np.abs(words)), words.shape))
    slot = feature*vocab + vocab - 1
    word = int(words[token, feature])
    l1 = int(np.abs(table).sum())
    amplitude = ((q//2 - abs(word))//(t*l1)) + 1
    if not 1 <= amplitude <= error_bound:
        raise ValueError("no bounded-amplitude wrap witness")
    # For one designated coefficient, the negacyclic convolution is a
    # signed permutation of the fixed table paired against the error.
    sign = 1 if word > 0 else -1
    error = np.zeros_like(table)
    for j, value in enumerate(table):
        error[(slot-j) % len(table)] = sign*amplitude*(1 if j <= slot else -1)*int(np.sign(value))
    convolution_error = sum(int(value)*int(error[(slot-j) % len(table)])*(1 if j <= slot else -1)
                            for j, value in enumerate(table))
    phase = word + t*convolution_error
    wrong = center(center(phase, q), t)
    if not (q//2 < abs(phase) < 3*q//2 and wrong != word):
        raise ValueError("expected exactly one wrong wrap")
    minimal_t = 2*abs(word) + 1
    if center(center(word + minimal_t*convolution_error, q), minimal_t) != word:
        raise ValueError("ideal unbatched modulus failed the witness")
    numerator = center(scale*word + convolution_error, q)
    if abs(numerator - scale*word)*2 >= scale:
        raise ValueError("coefficient CKKS did not round at the matched width")
    return {"token": token, "feature": feature, "index": slot, "word": word,
            "error_amplitude": amplitude, "convolution_error": convolution_error,
            "decoded_native_bgv": wrong, "decoded_ideal_bgv_and_ckks": word}


def native_c(checkpoint, source_path, words):
    source = pinned(source_path.read_bytes(), SOURCE_HASH, "llama2.c").decode()
    marker = ("        // residual connection\n        for (int i = 0; i < dim; i++) {\n"
              "            x[i] += s->xb[i];\n        }\n")
    if source.count(marker) != 1:
        raise ValueError("last residual marker must identify one pinned instruction")
    patched = source.replace(marker, marker + "        if (l == 0) write_values(trace, x, sizeof(float), dim);\n")
    driver = r"""
int main(int argc, char **argv) {
    uint32_t one = 1;
    if (argc != 3 || sizeof(float) != 4 || FLT_RADIX != 2 || FLT_MANT_DIG != 24 ||
        FLT_MAX_EXP != 128 || *(const unsigned char *)&one != 1 || fegetround() != FE_TONEAREST) {
        return EXIT_FAILURE;
    }
    trace = fopen(argv[2], "wb");
    if (!trace) return EXIT_FAILURE;
    Transformer model;
    build_transformer(&model, argv[1]);
    for (int token = 0; token < 512; ++token) forward(&model, token, 0);
    for (int token = 511; token >= 0; --token) forward(&model, token, 0);
    free_transformer(&model);
    return fclose(trace);
}
"""
    with TemporaryDirectory() as temp:
        work = Path(temp)
        (work/"capture.c").write_text(C_CAPTURE + patched + driver)
        subprocess.run(["clang", *C_FLAGS, str(work/"capture.c"), "-o", str(work/"capture"), "-lm"], check=True)
        subprocess.run([str(work/"capture"), str(checkpoint), str(work/"reference.f32le")], check=True)
        raw = (work/"reference.f32le").read_bytes()
    trace = np.frombuffer(raw, "<f4").reshape(2, *words.shape)
    np.testing.assert_array_equal(trace[0], trace[1, ::-1])
    error = words/1024 - trace[0]
    maximum = float(np.max(np.abs(error)))
    if not np.isfinite(error).all() or maximum > 5e-4:
        raise ValueError("quantized table missed the independent C precision gate")
    return {"source_sha256": SOURCE_HASH, "compiler": subprocess.check_output(["clang", "--version"], text=True).splitlines()[0],
            "forward_and_reverse_match": True, "forward_trace_sha256": sha256(trace[0].tobytes()).hexdigest(),
            "matching_rounded_words": int(np.sum(words == np.rint(trace[0].astype(float)*1024))),
            "maximum_absolute_error": maximum,
            "maximum_token_relative_error": float(np.max(np.linalg.norm(error, axis=1)/np.linalg.norm(trace[0], axis=1)))}


def run(checkpoint, fixture, c_source):
    result, bos_error = first_layer(pinned(checkpoint.read_bytes(), CHECKPOINT_HASH, "checkpoint"),
                                    json.loads(pinned(fixture.read_bytes(), FIXTURE, "sequence fixture")))
    rounded = np.rint(1024*result)
    if not np.isfinite(rounded).all() or np.max(np.abs(rounded)) > 32767:
        raise ValueError("table cannot be represented in the chosen int16 format")
    words = rounded.astype("<i2")
    error = float(np.max(np.abs(words / 1024 - result)))
    if error > 2**-11:
        raise ValueError("dyadic quantization exceeded its half-step")
    vocab, features = words.shape
    table = words.T[:, ::-1].ravel().copy()
    for token in range(vocab):
        translated = monomial(table, token)
        np.testing.assert_array_equal(translated[vocab-1::vocab], words[token])
        np.testing.assert_array_equal(monomial(translated, -token), table)
    e = 19
    m, l1 = int(np.abs(table).max()), int(np.abs(table).sum())
    t_ideal = 2*m + 1
    # Pinned Lattigo Parameters requires a root of order at least 16.
    # Unbatched level-zero decoding operates on the full Q-sized buffer.
    t_native = next_ntt(t_ideal-1, 8)
    t_full = next_ntt(t_ideal-1, len(table))
    scale = 2*e*l1 + 1
    bound_ckks = 2*(scale*m + e*l1)
    bound_bgv = 2*(m + t_native*e*l1)
    q_ckks, q_common = (next_ntt(b, len(table)) for b in (bound_ckks, bound_bgv))
    payload = table.tobytes()
    receipt = {
        "schema": "mollu/batch-077/terminal-table/v1", "source_sha256": sha256(Path(__file__).read_bytes()).hexdigest(),
        "layer_source_sha256": sha256(Path(__file__).with_name("stories_first_layer_fit.py").read_bytes()).hexdigest(),
        "checkpoint_sha256": CHECKPOINT_HASH, "role_of_fixture": "BOS cross-check", "fixture_sha256": FIXTURE,
        "numpy": np.__version__, "host": platform.platform(), "python": platform.python_version(), "bos_error": bos_error,
        "vocab": vocab, "features": features, "degree": len(table), "all_token_clear_layout_checks": vocab,
        "all_token_inverse_translation_checks": vocab, "table_bytes": len(payload), "table_sha256": sha256(payload).hexdigest(),
        "scale_for_released_words": 1024, "maximum_absolute_quantization_error": error,
        "table_l1": l1, "table_maximum_absolute": m, "error_coefficient_bound": e, "largest_convolution_error": e*l1,
        "ideal_plaintext_modulus": t_ideal, "unbatched_plaintext_modulus": t_native, "full_root_plaintext_modulus": t_full,
        "ckks_input_scale": scale, "ckks_sufficient_q_strict_lower_bound": bound_ckks,
        "bgv_sufficient_q_strict_lower_bound": bound_bgv, "ckks_q": q_ckks, "common_q": q_common,
        "modeled_coefficient_bytes_common_q": (4*len(table)*8),
        "modeled_bitpacked_bytes_common_q": (4*len(table)*q_common.bit_length()//8),
        "modeled_bitpacked_bytes_ckks_q": (4*len(table)*q_ckks.bit_length()//8),
        "bgv_wrap_at_ckks_q": wrap_check(words, table, e, q_ckks, t_native, scale),
        "independent_c_reference": native_c(checkpoint, c_source, words) if c_source else None,
    }
    return payload, receipt


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", type=Path, required=True)
    p.add_argument("--fixture", type=Path, required=True)
    p.add_argument("--c-source", type=Path)
    p.add_argument("--table-out", type=Path, required=True)
    a = p.parse_args()
    payload, receipt = run(a.checkpoint, a.fixture, a.c_source)
    a.table_out.write_bytes(payload)
    print(json.dumps(receipt, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
