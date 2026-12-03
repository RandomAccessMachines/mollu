# Batch 207 · Scalar AddNew leaves the wrong scale tag

The one-draw native probe stopped at warmup shift 0. The same compact B203 predecessor and legacy trained release passed. The scalar `AddNew` receiver failed the required metadata equality against the constant-vector path. The vector branch had the expected centered body coefficient `20,882,667,926` in every limb. The experiment saved the first error before continuing to the broadcast release. [Frozen protocol](207-native-scalar-factor-spec.md) · [Raw failure](../../benchmarks/batch-207-scalar-factor-raw.json)

The actual input scale is close to `17181904023.864216`. The exact signed rounding model and the binary64-scale vector model agree at the tested constant. The source of the discrepancy is the receiver. Lattigo `ckks.NewCiphertext` installs the default scale `2^34`. Its scalar `Add` computes the RNS integer with the input scale. The unary initializer copies NTT, batching and dimensions and leaves the receiver scale unchanged. The plaintext-element path assigns the common operand scale. Independent review traced these same code paths. The Go comparison found no differing NTT coordinate. Because the scalar metadata gate failed, the separate scalar body and mask assertions remained unexecuted, and their raw default-valued fields carry no arithmetic observation. [Lattigo receiver](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/ckks.go) · [Unary initializer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator.go) · [Scalar and plaintext adder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go)

The correctness worker built 22,020,096 B of legacy factor coefficient capacity across the four Q10 and four Q9 plaintexts. It also built the shared gamma and MLP preparation. The scalar-only representation held eight binary64 values and zero factor polynomial references. One temporary audit plaintext was used before rejection. The amount describes constructed and referenced operands in the shared worker. This draw did not evaluate the scalar inverse tree or provide timing and RSS evidence.

Protocol `33d08bb4664b49ab03d1a22629050d19671a250f`, compiled source `c91e888011589531b10204a7e447785908b3034f`, binary SHA-256 `0dfd86444feea5ecbc9da27a61d974d03c7af41ac57adde985d8ee6099f1511b`, and raw SHA-256 `de47fd2cb40a047605eeaed1a843fb61ccf1f14941c6c0ebe1f91e6dab6149af`. The ordinary macOS arm64 native test used Go 1.25.2 and Lattigo v6.2.0 with GOMAXPROCS=2, GOGC=100, and GOMEMLIMIT=4000MiB. The archived command consumed the one allowed key draw and exited nonzero. [Native log](../../benchmarks/batch-207-scalar-factor.log)

```sh
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_b207_scalar_factor
```

The executable archive replay passed. A separate corrected probe can initialize the scalar receiver with the input metadata before calling `Add` and exercise the unchanged three-phase correctness gate. B207 retains its scoped rejection.
