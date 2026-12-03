# Batches 158–163 reproduction

The frozen parent is `7d07bcc7d1f771b0b88f55274213c09c0bef0fc0`.
Native receipts also identify the actual source leaves. Some
were built with the original packing order. They are preserved
with their matching source digests in the replay. The corrected
pipeline uses the common center inside the trace. Arithmetic
fixtures are public and fixed. Native encryption and key draws
use fresh entropy. Measurements are diagnostic process CPU time
on an Apple M1 Max arm64 host running macOS 27.2.1, with Go
1.25.2, Lattigo v6.2.0, and the `tfhe-go` revision pinned in
`experiments/quantized/go.mod`. See the archived receipts for
precise operation boundaries and run order. No host reservation
was obtained and peak residency was not measured.

From the root, verify the finite witnesses and replay the
archived native outcomes and paired statistics. This replay
does not execute encrypted arithmetic or remeasure runtimes.

```sh
python3 -B -m experiments.stories_direct_gain_envelope --verify
python3 -B -m experiments.stories_small_gain_envelope --verify
python3 -B -m experiments.replay_aligned_gain \
  | diff - benchmarks/batches-158-163-aligned-gain-replay.json
```

For a new encrypted run, compile once and write receipts to a
fresh local directory. Reproducing the finite full scans also
requires NumPy 2.3.5 and the read-only checkpoint from B158.
The charged scalar and full-ring trials are opt-in.
[Full finite scan](158-gain-envelope.md) ·
[Full clip and alias scan](160-small-gain-envelope.md)

```sh
root="$PWD"
mkdir -p "$root/.check"
out="$(mktemp -d "$root/.check/b158-163-repeat.XXXXXXXX")"
python3 -B - <<'PY' > "$out/gain-f10-i32le.bin"
import struct
import sys
from experiments.stories_direct_gain_envelope import gain_table

words = gain_table()
sys.stdout.buffer.write(struct.pack(f'<{len(words)}i', *words))
PY
fixture="$root/benchmarks/batch-154-projection-fixture.json"
cd "$root/experiments/quantized"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
go test -c -o "$out/quantized.test"
MOLLU_B159_FIXTURE="$fixture" MOLLU_B159_MODE=diagnostic \
  MOLLU_B159_RECEIPT="$out/aligned.json" \
  "$out/quantized.test" -test.run '^TestBatch159AlignedTorusPhase$' -test.count=1
MOLLU_B161_FIXTURE="$fixture" MOLLU_B161_GAIN="$out/gain-f10-i32le.bin" \
  MOLLU_B161_RECEIPT="$out/scalar.json" \
  "$out/quantized.test" -test.run '^TestBatch161ScalarGainBridge$' -test.count=1
MOLLU_B162_FIXTURE="$fixture" MOLLU_B162_MODE=diagnostic \
  MOLLU_B162_RECEIPT="$out/simple-pack.json" \
  "$out/quantized.test" -test.run '^TestBatch162PackedGainIngress$' -test.count=1
MOLLU_B162_FIXTURE="$fixture" MOLLU_B162_MODE=fusion \
  MOLLU_B162_RECEIPT="$out/fused-pack.json" \
  "$out/quantized.test" -test.run '^TestBatch162PackedGainIngress$' -test.count=1
cd "$root"
python3 -B -m experiments.replay_aligned_gain --fresh-fusion "$out/fused-pack.json"
```

For the small fixtures use mode `small` for force-aligned and
ordinary packing runs and `fusion-small` for the fused comparison.
The scalar run has a fixed small ring. It writes the observations
even when the accuracy gate fails. The archived replay checks
the eight recorded return failures.
[Phase raw](../../benchmarks/batch-159-aligned-phase-full-raw.json) ·
[Scalar raw](../../benchmarks/batch-161-scalar-gain-raw.json) ·
[Packing raw](../../benchmarks/batch-162-packed-full-raw.json) ·
[Fusion raw](../../benchmarks/batch-163-fused-full-raw.json)

## Local verification

On macOS arm64, `bash tools/verify.sh` passed Lean kernel replay,
the axiom and statement audit, finite replays, 67 Python unit
tests and both Go suites. `bash tools/check-independent.sh`
checked 33,516 exported declarations with nanoda. The opt-in
encrypted trials above were executed separately from these checks.
