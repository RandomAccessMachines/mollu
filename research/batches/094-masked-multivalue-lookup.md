# Batch 094 full-mask shared blind rotation

Frozen on 2026-12-03 KST at `1dfb36a` before running the
encrypted experiment. Test the 8,192-coefficient intercept and
slope lookup from Batch 089 with the full negacyclic mask. Use a
fresh, masked short LWE encryption of a public gap and retain the
full rank-one GLWE output through both public products and
constant-term sample extraction. This establishes a necessary
precision and local cost test for the hybrid attention algorithm.
The checkpoint gaps, table, and fitted output gate remain fixed.
[Finite lookup](089-two-token-logit-lookup.md) · [Mask obstruction](093-multi-value-mask-compression.md) · [Carpov multi-value construction](https://d-nb.info/1228596468/34#page=7)

Use the pinned tfhe-go revision in the quantized module. Change the
stock ParamsUint4 ring and LUT degree from 2,048 to 8,192. Retain
the 820-dimensional short secret, block size four, rank one and each native
error sampler. Set the bootstrap order that selects short input
encryption and call only its blind rotation. Generate only the
blind rotation bank. Compare the inherited 22-bit base and one
digit, a 15-bit base with two digits, and an 8-bit base with six
digits. Their predicted raw key payloads are 205, 410 and 1,230
MiB respectively. The fine decompositions test whether the
precision bottleneck can be moved without assuming the raw
key saving survives. Larger digits improve storage and increase
both decomposition and evaluation sensitivity in different ways.
[Pinned blind rotation and modulus switch](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go)

For each of two independent secret draws use the same genuine
input ciphertexts and secret realization across the three
decompositions. Key errors are freshly sampled for each bank.
Take the archived worst neighbor-envelope token pair, the tokens
with maximum absolute actual gap, and the first two distinct
additional pairs drawn by PCG64 with seed `0xB094`. Test all eight
heads of each pair, then the signed address boundaries at exponents
`−4864, −3072, −1024, −272, −16, 0, 16, 272, 1024, 3072, 4864`.
Test one quarter step on either side within the stated radius,
together with the exact two extrema. Run a same-bank two-rotation
control at synthetic roster indices 0, 4, 8, 11, 15 and 21.
This control
compares noise from using the shared test polynomial with noise
from separately rotating the already weighted intercept and slope
polynomials. Measure local CPU and allocations as descriptive
data only. No competing precision or performance result is
selected after examining the probes.

For a gap word `L = 2^40 g`, set the unnoised torus input to
`L * 2^18 − 2^49 mod 2^64`. Exact per-word half-up switching takes
this word to `floor(256 g)` modulo `2N`. The backend actually
switches a floating representation of each component, so the
reference logs its rounding separately from exact half-up.
With the pinned plus-sign LWE phase `b + Σ a_i s_i`, let `r` be
the signed representative of the componentwise switched phase.
The expected accumulator is `X^(−r)·2^46 J`, with
`J = 1+X+⋯+X^(N−1)`. The public difference
`D_b=(1−X)F_b` gives `[X^(−r)·2^47 F_b]_0`. Validate actual
extracted phases against an independent exact word dot and
compare any implementation error in the split-FFT public
products with exact negacyclic convolution on the phase.
Propagate `e_A + g e_D` with the shared realized index. Record
the noised input phase, rounding displacement, full accumulator
residual norm and each extracted word's error separately. Raw
integer residuals and per-head affine errors belong to public
research inputs and disposable secret draws.
[Related modulus-switch correction using a function and derivative](https://eprint.iacr.org/2026/1533) · [Shared output-noise analysis](https://eprint.iacr.org/2026/2332)

Check four separate conditions. First, every chosen bin must stay
within the original half-bin envelope of its true encoded gap.
Second, report the observed coefficient maximum against the
deterministic sufficient shared-noise target `7.77932e−11`.
Also compare the **realized joint extracted error** with the
remaining finite feature margin, using the single public maximum
post-projection weight sum from Batch 089. Third, recombine all
eight measured outputs for the declared token pairs through W_O
and test the original `5e-4` feature gate. Fourth, charge the
complete BSK against the earlier 365 MiB gross raw key difference
before an actual bridge or any change to the packed comparator.
Precision from a sampled residual supplies no uniform guarantee.
Failure of the sufficient coefficient norm alone does not decide
the measured output condition. A prototype may advance only with
sampled evidence for both the lookup window and the remaining
feature margin and with room for a priced return. Full encrypted
input and output bridges and security equivalence require
independent evidence.

## Outcome

The local macOS ARM64 run completed 324 paired observations,
covering 108 distinct masked ciphertexts. The backend chose an
admissible bin in every arm. Maximal address displacements were
nine and eight exponents across the two draws. Both exact phase
calculations agreed on every extracted residual. The three banks
used 205, 410, and 1,230 MiB of raw words.

| Digits | Peak output error over both draws and all sampled model features | Worst shared affine error | Peak affine error on the two-rotation control probes |
| --- | ---: | ---: | ---: |
| 1 | 10.7129 | 15.4023 | 0.009507 |
| 2 | 0.241247 | 0.806384 | 4.0794e−5 |
| 6 | 0.009325 | 0.025385 | 2.3226e−6 |

Each shared profile fails the `5e-4` gate. The one-digit
profile also wraps at least one centered output in 17
executions. The six-digit profile exceeds the key allowance
and still misses precision. The ordinary direct controls use
the same full-mask key and index. Their much smaller sampled
errors support testing direct multi-output layouts without the
two public difference products. These direct controls cover
six synthetic probes per draw and do not qualify the original
full output roster.
[Raw ciphertext-phase measurements](../../benchmarks/batch-094-masked-multivalue-raw.json) ·
[Replay](../../benchmarks/batch-094-masked-multivalue-replay.json) ·
[Independent review](../reviews/batch-094-independent.md)

## Reproduction

```sh
mkdir -p .check/b094
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_masked_multivalue fixture \
  ../prune-fhe/build/session-v2/assets/stories260K.bin > .check/b094/fixture.json
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b094/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=3500MiB \
  MOLLU_B094_FIXTURE=../../.check/b094/fixture.json \
  MOLLU_B094_RECEIPT=../../.check/b094/fresh-raw.json \
  ../../.check/b094/quantized.test -test.v -test.run '^TestBatch094MaskedMultiValue$')
python3 -m experiments.stories_masked_multivalue replay \
  | diff - benchmarks/batch-094-masked-multivalue-replay.json
```
