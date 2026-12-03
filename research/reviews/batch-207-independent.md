# Batch 207 independent review

I reviewed the frozen protocol at `33d08bb`, native writer `c91e888`, and archived raw SHA-256 `de47fd2cb40a047605eeaed1a843fb61ccf1f14941c6c0ebe1f91e6dab6149af`. I verified the digest of the actual binary `0dfd86444feea5ecbc9da27a61d974d03c7af41ac57adde985d8ee6099f1511b`, all 121 source hashes and the fixture bindings. The replay reproduces the native rejection on macOS ARM64. I did not run another native draw. [Protocol](../batches/207-native-scalar-factor-spec.md) · [Native failure](../../benchmarks/batch-207-scalar-factor-raw.json) · [Process log](../../benchmarks/batch-207-scalar-factor.log)

```sh
uv run --offline --no-project --python 3.12.10 python -B \
  -m experiments.replay_b207_scalar_factor
```

## First failure, scale, and skipped checks

The control's complete warmup passed. The scalar branch stopped at its first Q10 root shift before any factor product or rescale and before either holdout. The exact dyadic scalar product and the binary64 vector convention both round to `20882667926`. The native vector has that Q0 constant, all coefficient patterns pass, and its mask and metadata match the input. The scalar output has different metadata and fails bit identity. The raw record omits a first differing NTT residue. Its zero scalar coefficient and false scalar mask/pattern fields are defaults left by a diagnostic guarded on metadata equality. They are skipped checks. No scalar fitted-output differential was executed.

The pinned source explains the failure. `ckks.AddNew` allocates a ciphertext with the parameter default scale `2^34`. The scalar branch uses `InitOutputUnaryOp`, which selects the level and copies NTT, batching and dimensions while leaving the existing scale. Scalar quantization then uses the **input** scale, about `17181904023.864216` in this probe, to add the real RNS constant to the body. That branch leaves the output at the default scale. The explicit plaintext path assigns the common operand scale. This is the expected metadata discrepancy on the retagged ciphertext, independent of the canonical constant. [Pinned scalar Add](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L51) · [Pinned ciphertext default](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/ckks.go#L36) · [Pinned unary metadata](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator.go#L162)

For the pinned eight head-zero constants and modeled Q10/Q9 input scales, I independently got matching integers from the scalar and vector conversions. The closest product is more than `0.02834786` coefficient units from a half-integer. These are predictions at the unexecuted additions. For a constant full real vector, the inverse FFT subtracts equal arguments in all losing branches and uses only powers of two in the surviving constant. Thus the binary64 first-coefficient difference has a direct codec interpretation on this fixture. A separately frozen test can initialize an output with a copy of the input metadata before `Add`, or use in-place scalar addition on a private input copy. The current result rejects the recorded `AddNew` path.

## Ownership and broadcast scope

The control uses head-dependent factors. The scalar branch replaces the inactive factors with the head-zero factors. Mathematical equality on active positions under exact zero inactive gamma comes from B205. This differs from the local comparison of equal public constants, and B207 stopped before testing the broadcast through trained release. [B205 clear scope](../batches/205-broadcast-inverse.md)

The scalar plan's copied factor arrays are set to nil; it retains eight float64 constants and shares gamma and the MLP. The actual legacy factor coefficient payload is 22,020,096 B, alongside 6,291,456 shared gamma coefficient B and the shared MLP coefficient count 159,383,552 B. The two native branches use one serialized bank of 1,459,672,030 B. This one failure run contains both legacy objects and an explicit vector encoding for each completed local audit. The ownership comparison isolates those persistent factor bytes, and supplies neither a standalone residency measurement nor a qualified scalar deployment. [Native driver](../../experiments/quantized/stories_b207_scalar_factor_test.go)
