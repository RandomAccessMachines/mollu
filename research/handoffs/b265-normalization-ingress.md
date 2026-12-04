# B267 preflight for the encrypted normalization after B265

On one fresh common N8,192 secret, the actual B265 paired shards
and shared-head control produced both encrypted states. Stock
Lattigo v6.2.0 Q0 `ScaleDown` rejected the original energy scale
`ΔE = 7·2^102/q1` at message ratio 256. Raw ratios 8 and 16
preserved the coefficients and scale in this entry helper.
The documented power-of-two scale rule for `Evaluate` requires
a separate check. Setting the unchanged energy arrays to the
largest admissible power-of-two input tag at ratio 8 (`2^51`)
made `ScaleDown` double every component coefficient modulo q0
and return scale `2^52`. The trusted centered phase radii became
0.02081513 for shards and 0.04315938 for the packed control,
both below `1/8` before any sparse bridge. The test compared all
16,384 NTT words and all 8,192 decrypted coefficients for each
passing call. ModUp and the remaining refresh stages were outside
the probe. [Frozen scope](b267-scaledown-admission-spec.md) ·
[Native receipt](../../benchmarks/batch-267-scaledown-scout-raw.json) ·
[Go log and lease](../../benchmarks/batch-267-scaledown-scout.log)

A fresh execution of the reproduction command passed on the same
platform using a detached checkout of the exact B265 producer.
Its strict-tag phase radii were 0.02081503 and 0.04315870.
[Fresh reproduction](../../benchmarks/batch-267-scaledown-replay-raw.json)

The exact B265 energy scales across all 72 timed outputs give
`q0/ΔE ≈ 9.142857`. At Q0 the stock multiplier is nearest integer
to `q0/(R·tag)`, with rejection below one half. A metadata-only
retag at ratio 256 cannot shrink the physical coefficients. The
finite fixture witnesses normalized magnitudes at least 0.00794
and 0.01523 under the granted incoming slot error, above `1/256`.
Re-encoding two fewer input scale bits remains a separate
experiment. At exact ratio 8 with the `2^51` tag, the ideal
full-slot coordinate analysis gives unit CtS period scaling and
an amplitude fix `2^55/(8·2·ΔE)` near `4/7` for StC. The older
B172 refresh uses a different base and its CtS factor of two
would change the model here. [Exact modeled replay](../../benchmarks/batch-267-rms-ingress-preflight.json) ·
[Pinned stock source](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go)

The ideal sine-only map with the prescribed amplitude correction
fails the `5e-4` energy-output gate on the packed control, even
with zero incoming error. Its mean imaginary energy `m` appears
at coefficient `N/2`, since that monomial is `i` in every chosen
slot. In the strict-tag branch the normalized coordinate is
`p=2·ΔE·m/q0`. The mean imaginary error after the ideal sine is
`|m|·(1−sin(2πp)/(2πp))`. Exact rational bounds give an error
strictly above `8.59e-4`. Any all-slot complex bound must cover
that mean. This rules out the uncorrected ideal sine at this
gain. It leaves stock polynomials with inverse correction and
different approximation designs open.
[Independent exact witness](../../benchmarks/batch-267-sine-counterexample.json)

Freeze the next candidate after exporting its actual EvalMod
polynomial, inverse correction, transform constants and full Q/P
exposure. Verify the strict ratio-eight energy refresh at the
realized prefix before producing new refresh keys at scale.
For negacyclic NTT basis compatibility, the archived q0, q1 and
P0 are all one modulo `2·16,384`. At `N=32,768`, q1 is 32,769
modulo `2N`, so the original two-level prefix cannot be reused
unchanged. At `N=65,536` all three fail the root condition.
Either price a compatible smaller bootstrap ring against its
actual exposure or freeze a new chain and requalify the producer.
Retain the original Q1 residual and multiply by the encrypted
inverse RMS. The control needs explicitly costed separation or
its own lane-wise polynomial and product. A usual complex
polynomial has different semantics. Require the common normalized
output through the same ciphertext lineage before measuring the
operator chain. [B265 measurement](../batches/265-paired-transport.md) ·
[DuetFHE lane-aware continuation](https://arxiv.org/html/2611.29350v2#S3.SS2)

## Reproduction

```sh
b265=benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14
python3.12 -B -m experiments.preflight_b267_rms_ingress "$b265/campaign.json" "$b265/summary.json" \
  benchmarks/batch-170-residual-rms-fixture.json | diff - benchmarks/batch-267-rms-ingress-preflight.json
python3.12 -B -m experiments.review_b267_sine_counterexample benchmarks/batch-170-residual-rms-fixture.json \
  | diff - benchmarks/batch-267-sine-counterexample.json
python3.12 -B - <<'PY'
import json
from pathlib import Path

data = json.loads(Path('benchmarks/batch-267-scaledown-scout-raw.json').read_text())
for degree in (8192, 16384, 32768, 65536):
    print(degree, [prime % (2*degree) for prime in data['q'] + data['p']])
PY

# Create a new isolated checkout for a fresh native draw.
root="$PWD"
source_rev=57ff0d9b452b6f2fa077ad48575719e8ca60e0cd
scratch=$(mktemp -d "$root/.check/b267-scaledown.XXXXXXXX")
git worktree add --detach "$scratch/source" "$source_rev"
test_source="$root/experiments/quantized/testdata/stories_b267_scaledown_test.go.txt"
cp "$test_source" "$scratch/source/experiments/quantized/stories_b267_scaledown_test.go"
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$scratch/fixture.json"
export MOLLU_B267_SOURCE="$source_rev" MOLLU_B267_OVERLAY_SOURCE="$test_source"
export MOLLU_B267_SPEC="$root/research/handoffs/b267-scaledown-admission-spec.md"
export MOLLU_B267_B170="$root/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B267_FIXTURE="$scratch/fixture.json" MOLLU_B267_RECEIPT="$scratch/native.json"
python3.12 -B tools/research_resources.py run --owner mollu-b267-scaledown --kind verification \
  --cpu 1 --ram-mib 2048 --scratch-mib 64 --wait-seconds 30 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB go -C "$scratch/source/experiments/quantized" \
  test -mod=readonly -p=1 -count=1 -v -run '^TestBatch267ScaleDownAdmission$'
```
