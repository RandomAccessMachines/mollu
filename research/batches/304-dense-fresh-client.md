# Batch 304 · Dense CI precision refusal closes the CPU comparison

The first CI-CKKS warmup failed the frozen 0.25 complex score
gate. Two of its 40,960 released scores exceeded that gate and
all rounded scores matched. Dense BGV had already passed its
warmup and first timed request exactly. The runner stopped at
the CI refusal, leaving zero complete latency pairs. B304
closes on a numerical result. The 5% latency and joint
practical targets are unevaluable.
[Frozen protocol](304-dense-fresh-client-spec.md) ·
[Bound attempt](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9)

## What the execution established

Both arms encrypt 64 columns under one fresh client key and
run the original two nonlinear classifier layers over 4,096
distinct query positions. Both release ten score ciphertexts
through the complete tight in-process serializer. The client
decrypts the reply, restores centers and returns every rounded
score. The preloaded server plan owns one serial workspace per
arm, and the fresh client owns each private codec binding.
The reply codec uses the same full ring and active Q0 in both
arms. Public preparation and trusted diagnostics sit outside
the measured transaction.
[Transaction implementation](../../experiments/quantized/two_stage_b304_dense_fresh_client_test.go)

| Arm | Executed requests | Maximum hidden complex error | Maximum raw score complex error | Raw scores outside gate | Wrong delivered integers | Tight packet bytes |
|---|---|---:|---:|---:|---:|---:|
| A · dense early-drop BGV | Calibration warmup and timed holdout | 0 | 0 | 0 | 0 | 7,833,664 |
| B · dense CI-CKKS m96 | Calibration warmup | 0.001233120887 | 0.283033327010 | 2 | 0 | 8,431,680 |

CI used the B303 input scale `96 · 2^22` and retained the
same Q and empty evaluation-key bank. The worst reported
score is column 9 of public calibration slot 840. The
decoded value was
`4959.71696667299 + 1.41497851146e-12 i` against the original
integer 4960. The hidden stage passed, and the first failed
endpoint is final score release. These observations leave the
relative source of the CKKS error within the second layer and
its drop unresolved. B303's two passing holdout draws retain
their sampled scope. B304 falsifies extending that qualification
to every request in this campaign.
[Previous scale qualification](303-ci-scale-spec.md) ·
[Exact native BGV scope](302-dense-native.md) ·
[Raw numerical evidence](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9/campaign.json)

Actual codec totals differ by 598,016 bytes, or 7.09% of the
CI packet pair. The CI comparator missed the required accuracy
gate for matched performance. Both arms used empty P and
zero evaluation-key bytes. Matched security, uniform decoded
precision and physical network and memory costs remain open.
The separate draft smoke passed one holdout request per arm
under an ordinary cooperative lease, before the clean bound
build. It supplies additional sampled correctness only.
[Draft accuracy smoke](../../benchmarks/batch-304-dense-fresh-client/accuracy-smoke.log)

## Observation and replay

The single attempt used Apple M1 Max, macOS arm64, Go 1.25.2
and Lattigo 6.2.0 with GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=2200MiB. The observer bound the clean compiled
revision `16dab001a11e74082e564894f8b7cda502e34d9c`
and executable SHA-256
`855fb5e3627fb38d9384cf946e5cd54c9c66441de82a7dc25a0e5edccfd74ebf`
to the launch, process, manifest, sample order and completion
bytes. Campaign SHA-256 is
`dc05251105cc1aa6ab351d22d0a7dff08c29b3df8750544b75fd29b4e76e3cbd`.
The reservation covered the 0.920 s launch-to-exit duration.
Three snapshots sampled no competitor, with a 0.968 s maximum
gap. Provenance passed, execution was incomplete by the
fail-fast rule, and timing was ineligible. The one timed BGV
request remains available as a raw observation. The replay
suppresses timing comparisons once either profile has a numerical
refusal. The stop rule closed the series after this attempt.
[Launch manifest](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9/expected.json) ·
[Observer](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9/observer.json) ·
[Prune hold](../../benchmarks/batch-304-dense-fresh-client/prune-hold.json) ·
[Replayed decisions](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9/summary.json)

```sh
bundle=benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9
python3.12 -B -S -m experiments.replay_b304_dense_fresh_client "$bundle" --verify-summary
python3.12 -B -S -m unittest experiments.test_b304_dense_fresh_client experiments.test_execution_provenance
```

The 28 focused Python tests passed, including first-warmup and
last-request refusal, nonfinite output, order, missing observations,
and the older observer provenance tests. B242 and B243 archival
replays passed. Clean preparation used the existing
`observe_cpu_window prepare --mode classifier-dense-fresh-client`
target. The exact build and campaign invocation, runtime
configuration and 60 s reservation are embedded in the manifest.
[Preparation log](../../benchmarks/batch-304-dense-fresh-client/prepare.log) ·
[Campaign wrapper receipt](../../benchmarks/batch-304-dense-fresh-client/attempt-1.log)

The next discriminator is a public CI release recentering screen.
Keep Q, the original released scores and the error gate fixed.
Measure whether a constant per score reduces centered Q0 coefficient
headroom consumption enough to support a larger input scale,
with the inverse constant added at client release. Score-center
shifts change the clear constant coefficient. Price the unchanged
off-constant peak before spending keys on a new qualification.
