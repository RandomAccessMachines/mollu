# Batch 052 complex-step evaluation passes a pretrained block

The degree-ten complex-step circuit returns all 64 real
outputs of the first Stories260K feed-forward block through
encryption. At the same ordered Q/P basis as the real
controls, it takes 272.66 ms end to end versus 290.82 ms
for the fastest passing real control. The paired median is
6.31% lower, with a gain in each of four independent key
blocks. Its serialized evaluation bank is 13,108,240 bytes
smaller, with equal wire bytes. This is a diagnostic CPU
comparison of one public-weight pretrained block.
[Frozen protocol](../batches/052-interval-controlled-ffn.md) ·
[Raw observations](../../benchmarks/batch-052-stories-ffn-cpu-m1max.json) ·
[Independent cost review](../reviews/batch-052-ffn-cost-independent.md)

## Approximation and arithmetic

The degree-ten interpolant is the first tested profile that
passes the three observed development splits and the 0.003
mesh gate. Its mesh error is 0.00293773. The largest tested
step that meets the calibrated drift bounds is `ε=1/64`.
Select both before capturing the four new contexts.

The usual real polynomial has 0.211% aggregate and 1.973%
worst-row error on the 256 new positions. The ideal
complex-step computation has 0.289% and 2.370%. Both pass
when restricted to the 248 positions with feature bytes
absent from development. Exact lifted FP32 inputs and
weights give a maximum full-block difference between the
polynomial paths of 0.00554212645 at zero-based held-out row
13, output coordinate 19. The independent replay expands
the finite binomial terms, while the archived receipt uses
integer Horner evaluation. The global rational box bound
uses wider independent-coordinate ranges than these samples.
[Model, exact witness and capture](../../benchmarks/batch-052-stories-ffn-transfer.json) ·
[Independent model review](../reviews/batch-052-model-independent.md)

Let `t=W1x/5`, `U=W3x`, and `F′=P`, the shared approximate
SiLU. One public transform forms `t+iεU`. After evaluating F
and applying W2, imaginary extraction and division by ε
approximates `W2(U P(t))`. This follows from the odd terms in
the binomial expansion checked in Lean. With public weights
and client-owned input, the terminal arm decodes the
imaginary coordinate. The real-output arm applies conjugation
homomorphically before the existing down-map rescale. This
charges a capped evaluation key and preserves the comparison's
output scale and level. Model fidelity and ciphertext error
each have their own executable checks.
[Exact polynomial theorem](../../Mollu/ComplexStep.lean) ·
[Pinned Go evaluator](../../experiments/quantized/stories_ffn_ckks_test.go)

## CPU results

All five modes use `N=16384`, 32 queries and all eight Q
primes. The same fitted P is the source of both mathematical
paths. All arms pass the full output contract and the
`5e-4` absolute backend correspondence gate. The P40
correctness trial failed that absolute gate for all arms.
Changing only to the declared P52 corrected the sampled
failures. That is evidence that the exact auxiliary basis
matters, with the largest measured errors in the arms that
amplify the injected imaginary component by 64.
[P40 pilot](../../benchmarks/batch-052-stories-p40-gate.txt) ·
[P52 pilot](../../benchmarks/batch-052-stories-p52-gate.txt)

| Arm | Complete median | Serialized key bank | Median allocated bytes |
| --- | ---: | ---: | ---: |
| Separate real projections | 403.47 ms | 311.454 MB | 50.241 MB |
| Packed split | 290.82 ms | 326.135 MB | 51.786 MB |
| Packed factored | 300.94 ms | 326.135 MB | 63.514 MB |
| Terminal complex step | 270.26 ms | 311.454 MB | 47.314 MB |
| Real complex step | 272.66 ms | 313.027 MB | 47.843 MB |

Each request and reply pair uses 2,360,044 bytes. Complete
time includes client encode, encryption, both native
serialization round trips, the full evaluator, decryption
and release. The 2.31 GB process peak contains all prepared
plans and is shared across the experiment. The allocations
in the table measure churn, and the key sizes count the
serialized banks actually generated for each arm.

The strongest common-basis control shares a fused input
projection already. The candidate replaces its high-level
conjugation with a late capped conjugation and folds the
up product into a scalar holomorphic evaluation. It spends
about 2.59 ms on late real extraction. Complex-step
differentiation, complex packing and even/odd SiLU
approximation come from the cited prior work.
The contribution here is the specific gated contraction
and its end-to-end evaluation, with novelty provisional.
[Comparison replay](../../benchmarks/batches-052-053-stories-ffn-comparison.json) ·
[Closest primary references](../literature.md#batches-051053-gated-ffn-contractions)

At this common basis, the real candidate's median ratio
including measured setup and two requests is 0.9665.
Both the balanced real control and the stepped paths can
use shorter prefixes. Batch 053 executes that stronger
comparison without changing the model or step.
[Prefix result](batch-053.md)

## Capture and replay

Use the Batch 050 and 051 captures as development data. With
Python 3.12 and NumPy 2.3.5, regenerate the profile and holdout
fixture on a single local thread. Keep Go's JSON input outside
the measured interval. The comparison command is in Batch 053.
[Batch 051 replay](batch-051.md#replay) ·
[Go runner and receipt audit](batch-053.md#reproduction)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
mkdir -p .check/b052
python3 -m experiments.stories_ffn_interval calibrate \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  > .check/b052/profile.json
python3 -m experiments.capture_stories_ffn --out .check/b052/fresh \
  --prompt-file research/fixtures/stories260k-ffn-052-prompts.json \
  --prompt-sha256 6ef4ba902117f6b51cab2ccfb8f5248bef678d9fcd24a7dce912c9dab6a102eb
python3 -m experiments.stories_ffn_interval evaluate \
  .check/b050/stories260k-ffn-trace.json .check/b051/fresh/stories260k-ffn-trace.json \
  .check/b052/fresh/stories260k-ffn-trace.json .check/b052/profile.json \
  --go-fixture .check/b052/encrypted-fixture.json > .check/b052/transfer-replay.json
(cd experiments/quantized && GOMAXPROCS=1 \
  MOLLU_STORIES_FFN_FIXTURE="$PWD/../../.check/b052/encrypted-fixture.json" \
  MOLLU_STORIES_FFN_AUX_LOG=52 go test -count=1 -v -run '^TestStoriesFFNCKKS$')
```
