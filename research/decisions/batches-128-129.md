# Decisions from Batches 128–129

The finer two-field bundle passes the complete sampled residue
fold, with 21.71% lower median paired CPU and 66.53% more
serialized reusable key bytes than separate lookup. The
two-field modulus still misses the signed output contract.
Rounding prepared value weights reduces that exact output
requirement from 59 to 32 bits across the full finite model,
with a 27-bit public shift. Retain this as a measured two-field
tradeoff and a clear wider-field construction to test.
[B128](../batches/128-deep-bundled-value.md) · [B129](../batches/129-rounded-value-weights.md)

The larger grid rejects the apparently passing nine-pair
shift 28. Preserve the held-out example and the full failing
grid. Use shift 27 for a broader encrypted experiment. The
profile still needs more capacity than two copies of the
passing `29,041` carrier. Test the balanced two-pair cover
with largest plaintext prime 337 and a matched separate-field
control, with exact full projected outputs as the decision
point. Screen the actual right-weight magnitudes and share
the raised left ciphertexts across all feature blocks before
measuring. That isolates the wider-field question and avoids
repeating left rotations for every four-feature block.

Under the current stride-four schedule, the modeled four-field
64-feature path needs 1,024 external products and 545,516,928
prepared bytes per query even with complete reuse of left
lookups. The count includes 1,024 524,480-byte gadgets, 64
field means and eight short ciphertexts. This is format
accounting for the current prepared interface, with no
measured full execution or matched CKKS result. The packed
CKKS control covers 64 real features and eight distinct
queries at about 0.34 s amortized CPU per query in its
two fully occupied observations. B128 is one query and four
features with a different encrypted input and output contract.
Future algorithm work needs a packed contraction or a cheaper
producer of the complete prepared value input.
[CKKS observations](../batches/110-packed-attention-control.md) · [Independent review](../reviews/batches-128-129-independent.md) · [Verification](../reviews/batches-128-129-verification.md)

## Reproduction

The B128 collector ran on Apple M1 Max, macOS 27.2.1 arm64
and Go 1.25.2. The two key blocks use fresh entropy. The
process CPU comparison was diagnostic without a cooperative
reservation. The archived gate validates the measured raw
artifact and confirms both arms.

```sh
mkdir -p .check/reproduce-deep-value
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/reproduce-deep-value/quantized.test)
(cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B128_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B128_VALUES=../../benchmarks/batch-109-modular-value-fixture.json \
  MOLLU_B128_RECEIPT=../../.check/reproduce-deep-value/raw.json \
  ../../.check/reproduce-deep-value/quantized.test -test.run '^TestBatch128DeepValueFold$' -test.v)
for arm in separate bundle; do
  python3 -m experiments.stories_field_bridge 128 --require-arm "$arm" \
    --raw .check/reproduce-deep-value/raw.json --binary .check/reproduce-deep-value/quantized.test || exit
done
python3 -m experiments.stories_rounded_weights | diff - benchmarks/batch-129-rounded-value-weights.json
python3 -m experiments.stories_rounded_weights --check-witness benchmarks/batch-129-held-out-witness.json
```

The optional full-grid scan was run locally on the host with
Python 3.12.10 and NumPy 2.3.5. The checkpoint is read from
Prune's local assets and checked against its pinned hash.
Both shift receipts come from the commands below. The ordinary
repository gate checks the exact nine-pair sweep and the
compact held-out witness without the external checkpoint.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
for shift in 27 28; do
  python3 -m experiments.stories_rounded_weights_full --shift "$shift" \
    --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
    | diff - "benchmarks/batch-129-full-grid-r$shift.json"
done
```
