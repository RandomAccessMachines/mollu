# Projection ingress reproduction

Measured on Apple M1 Max, macOS 27.2.1 build 26B131, Go 1.25.2,
Lattigo v6.2.0, Python 3.12.10 and NumPy 2.3.5. The public checkpoint
hash is pinned in the fixtures. Timings use process CPU and are
diagnostic. They have no reserved-host confirmation. Go raw
receipts include the compiled binary hash and actual package source
hashes. Historical builds used the source present at each run. A
fresh compile can include additional test files. Each block uses
fresh key entropy and separate ciphertext randomness. All timed
inputs come from the fixed 32-pair roster. Its disjoint warmup uses
one example repeated across the same layout. Sources for the finite
integer runs are committed and the benchmark receipts link the
fixture and executed profile.

From the repository root regenerate the public fixtures and full
finite scans with the pinned model and environment.

```sh
out="$PWD/.check/b154-157-reproduction"
mkdir -p "$out"
checkpoint="$PWD/../prune-fhe/build/session-v2/assets/stories260K.bin"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B -m experiments.stories_projection_ingress --checkpoint "$checkpoint" --mode fixture > "$out/f20.json"
python3 -B -m experiments.stories_projection_ingress --checkpoint "$checkpoint" --mode finite > "$out/coarse.json"
python3 -B -m experiments.stories_centered_split_grid "$checkpoint" > "$out/split-finite.json"
python3 -B -m experiments.stories_compact_gap_fixture "$checkpoint" > "$out/f14.json"
cmp "$out/f20.json" benchmarks/batch-154-projection-fixture.json
cmp "$out/f14.json" benchmarks/batch-157-f14-projection-fixture.json
python3 -B -m experiments.replay_projection_ingress > "$out/replay.json"
cmp "$out/replay.json" benchmarks/batches-154-157-projection-ingress-replay.json
```

Set `out` to a fresh result directory when running all Go checks.
The full finite rescan requires the checkpoint. The archived gate,
scalar witnesses and timings replay without it.

```sh
root="$PWD"
cd "$root/experiments/quantized"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
go test -c -o "$out/quantized.test"
MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
MOLLU_B154_FIXTURE="$out/f20.json" MOLLU_B154_MODE=diagnostic \
MOLLU_B154_RECEIPT="$out/ckks.json" "$out/quantized.test" -test.run '^TestBatch154ProjectionIngress$' -test.v -test.count=1
MOLLU_B156_FIXTURE="$out/f20.json" MOLLU_B156_MODE=small MOLLU_B156_RECEIPT="$out/small.json" \
  "$out/quantized.test" -test.run '^TestBatch156CenteredSplitDot$' -test.v -test.count=1
MOLLU_B156_FIXTURE="$out/f20.json" MOLLU_B156_MODE=diagnostic MOLLU_B156_RECEIPT="$out/split.json" \
  "$out/quantized.test" -test.run '^TestBatch156CenteredSplitDot$' -test.v -test.count=1
MOLLU_B157_F20="$out/f20.json" MOLLU_B157_F14="$out/f14.json" MOLLU_B157_RECEIPT="$out/compact.json" \
  "$out/quantized.test" -test.run '^TestBatch157CompactGap$' -test.v -test.count=1
```

## Local verification

On 2026-12-03 KST the macOS ARM64 run of `tools/verify.sh` passed
with Lean 4.29.1. The statement audit retains every prior interface
and adds the four frozen ingress targets. Go passed both modules,
and Python passed the artifact gates and all 67 unit tests. The
opt-in native campaigns above were also executed separately. The
standalone `tools/check-independent.sh` passed with 33,501 declarations
under its pinned nanoda revision. The source audit found only the
existing allowed foundational axioms. Both generated projection
fixtures replayed byte-for-byte. [Independent review](../reviews/batches-154-157-independent.md)
