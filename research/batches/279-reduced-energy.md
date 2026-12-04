# Batch 279 · Reduced energy modulus misses the chart gate

At q₀ = 16580609, both encrypted layouts kept the B271 residual
accuracy and passed the strict ScaleDown check. Both failed the
original 5e-4 coefficient chart gate. An exact ideal fold
applied to the actual pre-fold phase still fails in both arms.
The experiment stops after its first fresh paired draw.
[Frozen protocol](279-reduced-energy-spec.md) ·
[Native receipt](../../benchmarks/batch-279-reduced-energy-raw.json) ·
[Exact phase replay](../../benchmarks/batch-279-reduced-energy-replay.json)

| Worst error or diagnostic | B, real shards | C, shared-head pair |
|---|---:|---:|
| Retained Q1 residual, complex model error | 3.1241e-4 | 3.1745e-4 |
| Native Q0 chart, model error | 4.0814e-3 | 5.1205e-3 |
| Native Q0 chart, off-support error | 5.5684e-3 | 1.9499e-3 |
| Ideal fold of actual pre-fold phase, model error | 3.7836e-3 | 4.3861e-3 |
| Ideal fold of actual pre-fold phase, off-support error | 3.9527e-3 | 6.4628e-4 |
| Peak actual-minus-ideal fold, centered words | 2,323 | 1,768 |
| Strict principal magnitude divided by q₀ | 0.08562388 | 0.08564595 |

B checks 32 real chart coefficients. C checks sixteen complex
pairs of individually supported coefficients with a Euclidean
error gate. Both have a common final chart scale of about
906,727, giving about 453.36 centered words for the chart
accuracy gate. Rounding only the final ideal words would
contribute at most half a count per real coordinate.
This is a strictly weaker effect than the observed errors.
The strict clone reached 2²¹ at Q0 and doubled each of its
16,384 active NTT words. The independent replay checks the
centered doubling and the observed principal phases against
q₀/8. These admissions alone do not establish accurate energy.

The Q0 pre-fold phases are saved as signed little-endian int32
words. The replay sums the full 64 automorphism images directly
in the negacyclic ring and compares this to the native sequence
of switched folds. It locates an accuracy failure upstream
of the fold as well as a separate native fold error. Relative
to complex decoded actual inputs, the square diagnostic
residual is 1.74e-11 in B and 1.26e-3 in C; the diagonal
plus rescale diagnostic residual is 0.0683 and 0.0825
in complex slot units, respectively. These are local tests
against their stated references and use different norms
from the final chart gate. They do not separate diagonal
encoding from switch and rescale noise, or isolate
C's conjugation error within its square.

## Cost

Both serialized packets still use 2,361,698 native bytes.
The actual 19-object key union still uses 7,736,576 seeded
bytes and 15,466,496 expanded coefficient bytes, with
four Q2, ten Q1 and five Q0 objects. The narrower q₀ changes
the coefficients' ideal bit width. A hypothetical coefficient
bit packing with native headers would reduce each packet to
1,417,570 B. The executed serializer retains 64-bit words,
and this run establishes no latency, residency, or
cryptographic security improvement.
[Producer control and representation](271-paid-scale-rms.md)

## Reproduction

Source `9f617e461afd23f065bb425336d4c8c71c98118d`,
Lattigo v6.2.0, macOS arm64 and Go 1.25.2. The single local
fresh key draw used cooperative CPU reservation
`17d2202f-62b5-4e90-af72-3af2da323199`. The Go test
completed and recorded the numerical rejection. The Python
3.12.12 exact phase and cost replay passed. ModUp, CtS and
functional evaluation were not executed.

```sh
python3.12 -B -m experiments.replay_b279_reduced_energy \
  | diff - benchmarks/batch-279-reduced-energy-replay.json

out=$(mktemp -d "${TMPDIR:-/tmp}/mollu-b279.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
python3.12 tools/research_resources.py run --owner mollu-b279 --kind verification \
  --cpu 1 --ram-mib 2600 --scratch-mib 160 --wait-seconds 20 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B279_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B279_FIXTURE="$out/fixture.json" MOLLU_B279_RECEIPT="$out/native.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v \
  -run '^TestBatch279ReducedEnergy$'
```

The next bounded comparison should increase q₀ and the
physical producer scale while retaining the narrow scalar
primes and a separately priced CtS limb. Require the same
accuracy and strict admission contract before any
functional refresh bank is considered.
