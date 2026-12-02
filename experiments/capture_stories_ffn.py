"""Capture layer-zero Stories260K FFN tensors from the pinned llama2.c reference.

Run `python3 experiments/capture_stories_ffn.py` from the Mollu checkout.
The JSON manifest describes two little-endian float32 blobs in .check/b050.
"""

import argparse
from hashlib import sha256
import json
import math
from pathlib import Path
import platform
import struct
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
PROMPTS = ROOT / "research/fixtures/stories260k-ffn-prompts.json"
PROMPTS_HASH = "b87060ea667c07d66b85bc855386e0e0f3cd576fa8c9942ae8f8e66b9c0ae364"
SOURCE_REV = "350e04fe35433e6d2941dce5a1f53308f87058eb"
SOURCE_ROOT = f"https://raw.githubusercontent.com/karpathy/llama2.c/{SOURCE_REV}"
SOURCE_HASH = "9c4f2d5c6ae01b71726d1cc37530d71e60bff0ec7cc012565f16a43c1ca658bd"
MODEL_REV = "cbffbc90324256436c13dc6b4592c82c1e716354"
MODEL_ROOT = f"https://huggingface.co/karpathy/tinyllamas/resolve/{MODEL_REV}/stories260K"
CHECKPOINT = "stories260K.bin"
TOKENIZER = "tok512.bin"
CHECKPOINT_HASH = "b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696"
TOKENIZER_HASH = "e6e45b754b603ab1fb1a31e59c1ebbee92a789504c3ddf6debb6bd3c106222d6"
CONFIG = (64, 172, 5, 8, 4, 512, 512)
POSITIONS = 64
SPLITS = ("calibration",) * 4 + ("held_out",) * 4
FIELDS = {"x": {"offset": 0, "width": 64}, "g": {"offset": 64, "width": 172},
          "u": {"offset": 236, "width": 172}, "h": {"offset": 408, "width": 172},
          "y": {"offset": 580, "width": 64}}
TRACE_WIDTH = 644
C_FLAGS = ("-std=c11", "-O2", "-ffp-contract=off", "-fno-fast-math", "-DTESTING",
           "-D_POSIX_C_SOURCE=200809L")

C_CAPTURE = r"""
#include <fenv.h>
#include <float.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static FILE *trace;

static void write_values(FILE *out, const void *values, size_t size, size_t count) {
    if (fwrite(values, size, count, out) != count) {
        perror("writing capture");
        exit(EXIT_FAILURE);
    }
}

static void capture_projections(const float *x, const float *g, const float *u,
                                int dim, int hidden) {
    write_values(trace, x, sizeof(float), dim);
    write_values(trace, g, sizeof(float), hidden);
    write_values(trace, u, sizeof(float), hidden);
}

static void capture_product(const float *h, const float *y, int dim, int hidden) {
    write_values(trace, h, sizeof(float), hidden);
    write_values(trace, y, sizeof(float), dim);
}
"""

C_MAIN = r"""
int main(int argc, char **argv) {
    uint32_t one = 1;
    if (argc != 13 || sizeof(int) != 4 || sizeof(float) != 4 ||
        FLT_RADIX != 2 || FLT_MANT_DIG != 24 || FLT_MAX_EXP != 128 ||
        *(const unsigned char *)&one != 1 || fegetround() != FE_TONEAREST) {
        fputs("capture requires eight prompts and little-endian binary32\n", stderr);
        return EXIT_FAILURE;
    }
    trace = fopen(argv[3], "wb");
    FILE *tokens_out = fopen(argv[4], "wb");
    if (!trace || !tokens_out) {
        perror("opening capture files");
        return EXIT_FAILURE;
    }
    Tokenizer tokenizer;
    build_tokenizer(&tokenizer, argv[2], 512);
    for (int prompt = 5; prompt < argc; ++prompt) {
        int *tokens = malloc((strlen(argv[prompt]) + 3) * sizeof(int));
        if (!tokens) return EXIT_FAILURE;
        int count = 0;
        encode(&tokenizer, argv[prompt], 1, 0, tokens, &count);
        if (count < 65 || tokens[0] != 1) {
            fprintf(stderr, "prompt %d has %d tokens or is missing BOS\n", prompt - 5, count);
            return EXIT_FAILURE;
        }
        write_values(tokens_out, &count, sizeof(int), 1);
        write_values(tokens_out, tokens, sizeof(int), 65);
        Transformer model;
        build_transformer(&model, argv[1]);
        for (int pos = 0; pos < 64; ++pos) forward(&model, tokens[pos], pos);
        free_transformer(&model);
        free(tokens);
    }
    free_tokenizer(&tokenizer);
    int status = fclose(trace);
    if (fclose(tokens_out) || status) {
        perror("closing capture files");
        return EXIT_FAILURE;
    }
    return EXIT_SUCCESS;
}
"""


def pinned(raw, expected, name):
    if sha256(raw).hexdigest() != expected:
        raise ValueError(f"{name} differs from its frozen SHA-256")
    return raw


def load_prompts(path=PROMPTS, expected_hash=PROMPTS_HASH):
    data = json.loads(pinned(path.read_bytes(), expected_hash, "prompt fixture"))
    prompts = data["prompts"]
    if (data["source_revision"] != SOURCE_REV or data["positions_per_prompt"] != POSITIONS
            or tuple(p["split"] for p in prompts) != SPLITS):
        raise ValueError("inconsistent prompt split or capture source")
    return prompts


def layer_weights(checkpoint):
    header = struct.Struct("<7i")
    if header.unpack_from(checkpoint) != CONFIG or len(checkpoint) != 1056540:
        raise ValueError("unexpected checkpoint geometry")
    dim, hidden, layers, heads, kv_heads, vocabulary, _ = CONFIG
    kv_width = dim * kv_heads // heads
    gamma = vocabulary * dim + layers * (dim + 2 * dim * dim + 2 * dim * kv_width)
    w1 = gamma + layers * dim
    w2 = w1 + layers * hidden * dim
    w3 = w2 + layers * hidden * dim
    fields, blocks, offset = {}, [], 0
    for name, start, shape in (("gamma", gamma, [dim]), ("w1", w1, [hidden, dim]),
                               ("w3", w3, [hidden, dim]), ("w2", w2, [dim, hidden])):
        length = math.prod(shape)
        blocks.append(checkpoint[header.size + 4 * start:header.size + 4 * (start + length)])
        fields[name] = {"offset": offset, "shape": shape}
        offset += length
    return b"".join(blocks), fields


def instrument(source):
    for marker, hook in (
        ("        matmul(s->hb2, s->xb, w->w3 + l*dim*hidden_dim, dim, hidden_dim);\n",
         "        if (l == 0) capture_projections(s->xb, s->hb, s->hb2, dim, hidden_dim);\n"),
        ("        matmul(s->xb, s->hb, w->w2 + l*dim*hidden_dim, hidden_dim, dim);\n",
         "        if (l == 0) capture_product(s->hb, s->xb, dim, hidden_dim);\n"),
    ):
        if source.count(marker) != 1:
            raise ValueError("capture hook does not identify one pinned operation")
        source = source.replace(marker, marker + hook)
    return (C_CAPTURE + source + C_MAIN).encode("utf-8")


F32 = struct.Struct("<f")


def binary32(value):
    return F32.unpack(F32.pack(value))[0]


def verify_projection(weights, x, expected):
    width = len(x)
    for index, recorded in enumerate(expected):
        result = 0.0
        for w, v in zip(weights[index * width:(index + 1) * width], x, strict=True):
            result = binary32(result + binary32(w * v))
        if F32.pack(result) != F32.pack(recorded):
            raise ValueError(f"observed projection differs from scalar binary32 at coordinate {index}")


def verify_trace(trace, weights, weight_fields):
    rows = len(SPLITS) * POSITIONS
    if len(trace) != 4 * rows * TRACE_WIDTH:
        raise ValueError("unexpected trace length")
    if not all(math.isfinite(v) for (v,) in struct.iter_unpack("<f", trace)):
        raise ValueError("nonfinite tensor element")
    tensors = {name: struct.unpack_from(f"<{math.prod(field['shape'])}f", weights, 4 * field["offset"])
               for name, field in weight_fields.items()}
    layout = struct.Struct(f"<{TRACE_WIDTH}f")
    max_product_error = 0.0
    for prompt in range(len(SPLITS)):
        for pos in (0, POSITIONS - 1):
            row = layout.unpack_from(trace, layout.size * (prompt * POSITIONS + pos))
            x, g, u, h, y = (row[f["offset"]:f["offset"] + f["width"]] for f in FIELDS.values())
            verify_projection(tensors["w1"], x, g)
            verify_projection(tensors["w3"], x, u)
            reference = [a / (1.0 + math.exp(-a)) * b for a, b in zip(g, u, strict=True)]
            # Diagnostic agreement with binary64 SiLU and its product.
            for actual, expected in zip(h, reference, strict=True):
                max_product_error = max(max_product_error, abs(actual - expected))
                if not math.isclose(actual, expected, rel_tol=2**-19, abs_tol=2**-30):
                    raise ValueError("observed SwiGLU differs from reference")
            verify_projection(tensors["w2"], h, y)
    return {"positions_per_prompt": [0, POSITIONS - 1], "bit_exact_binary32_projections": True,
            "binary64_swiglu_max_absolute_error": max_product_error}


def capture(args, prompts_path=PROMPTS, prompts_hash=PROMPTS_HASH):
    prompts = load_prompts(prompts_path, prompts_hash)
    weights, weight_fields = layer_weights(pinned((args.assets / CHECKPOINT).read_bytes(),
                                                  CHECKPOINT_HASH, "checkpoint"))
    pinned((args.assets / TOKENIZER).read_bytes(), TOKENIZER_HASH, "tokenizer")
    if args.source:
        source = args.source.read_bytes()
    else:
        with urlopen(f"{SOURCE_ROOT}/run.c", timeout=30) as response:
            source = response.read(128 * 1024)
    program = instrument(pinned(source, SOURCE_HASH, "llama2.c run.c").decode("utf-8"))
    compiler = subprocess.check_output([args.cc, "--version"], text=True).splitlines()[0]
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out) as dirname:
        temp = Path(dirname)
        c_file, exe, trace_file, tokens_file = (temp / name for name in
                                                ("capture.c", "capture", "trace.bin", "tokens.bin"))
        c_file.write_bytes(program)
        subprocess.run([args.cc, *C_FLAGS, str(c_file), "-o", str(exe), "-lm"], check=True)
        subprocess.run([str(exe), str((args.assets / CHECKPOINT).resolve()),
                        str((args.assets / TOKENIZER).resolve()), str(trace_file), str(tokens_file),
                        *(p["text"] for p in prompts)], check=True)
        trace = trace_file.read_bytes()
        verification = verify_trace(trace, weights, weight_fields)
        token_data = tokens_file.read_bytes()

    token_layout = struct.Struct(f"<{POSITIONS + 2}I")
    if len(token_data) != token_layout.size * len(prompts):
        raise ValueError("unexpected token receipt length")
    prompt_records = []
    for prompt, (count, *ids) in zip(prompts, token_layout.iter_unpack(token_data), strict=True):
        if count < len(ids) or ids[0] != 1 or any(i >= CONFIG[5] for i in ids):
            raise ValueError(f"invalid token sequence for {prompt['id']}")
        prompt_records.append({"id": prompt["id"], "split": prompt["split"],
                               "token_count": count, "token_ids": ids})

    trace_name, weights_name = "stories260k-ffn-trace.f32le", "stories260k-ffn-weights.f32le"
    receipt = {
        "schema": "mollu/batch-050/stories260k-ffn-capture/v1", "checkpoint_header": CONFIG,
        "source": {"revision": SOURCE_REV, "url": f"{SOURCE_ROOT}/run.c", "sha256": SOURCE_HASH,
                   "license": f"{SOURCE_ROOT}/LICENSE", "instrumented_sha256": sha256(program).hexdigest(),
                   "extractor_sha256": sha256(Path(__file__).read_bytes()).hexdigest()},
        "model": {"revision": MODEL_REV, "checkpoint_url": f"{MODEL_ROOT}/{CHECKPOINT}",
                  "tokenizer_url": f"{MODEL_ROOT}/{TOKENIZER}", "checkpoint_sha256": CHECKPOINT_HASH,
                  "tokenizer_sha256": TOKENIZER_HASH},
        "environment": {"platform": platform.platform(), "python": platform.python_version(),
                        "compiler": compiler, "flags": C_FLAGS, "threads": 1},
        "prompt_file_sha256": prompts_hash, "prompts": prompt_records, "layer": 0,
        "positions_per_prompt": POSITIONS, "teacher_forced": True, "fields": FIELDS,
        "trace": {"file": trace_name, "dtype": "<f4", "shape": [len(prompts), POSITIONS, TRACE_WIDTH],
                  "sha256": sha256(trace).hexdigest()},
        "weights": {"file": weights_name, "dtype": "<f4", "fields": weight_fields,
                    "sha256": sha256(weights).hexdigest()},
        "verification": verification,
    }
    (out / trace_name).write_bytes(trace)
    (out / weights_name).write_bytes(weights)
    manifest = out / "stories260k-ffn-trace.json"
    manifest.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, default=ROOT.parent / "prune-fhe/build/session-v2/assets")
    parser.add_argument("--source", type=Path, help="use a local copy of the pinned run.c")
    parser.add_argument("--cc", default="cc", help="C compiler command")
    parser.add_argument("--out", type=Path, default=ROOT / ".check/b050")
    parser.add_argument("--prompt-file", type=Path)
    parser.add_argument("--prompt-sha256")
    args = parser.parse_args()
    if (args.prompt_file is None) != (args.prompt_sha256 is None):
        parser.error("--prompt-file and --prompt-sha256 must appear together")
    print(capture(args, args.prompt_file or PROMPTS, args.prompt_sha256 or PROMPTS_HASH))


if __name__ == "__main__":
    main()
