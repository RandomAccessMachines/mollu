# Batch 285 · Independent scalar-trace review

Both recorded zero-mask traces fail the original `5e-4`
inverse gate. The retry executed the frozen protocol at source
`f125330133d475321dc09d03d171676dd379b4db`. The earlier build
never executed. Its correction changes the matrix wrapper
used to read the stored public diagonals. The native receipt
SHA-256 is `7585ed7937a4a117931890d70ac6260b005f7aa02f95c2522c812262bcf10ff4`.
[Frozen protocol](../batches/285-scalar-trace-spec.md)
· [Raw trace](../../benchmarks/batch-285-scalar-trace-raw.json)

## Public matrix gate

The pinned matrix encoder stores each BSGS diagonal rotated
by minus its giant index. The review confirmed the readout
removes Montgomery representation, decodes at Q0, then
applies the positive giant rotation for slot comparisons.
The integer comparison uses the matching stored ordering.
Both profiles have sixteen diagonals and 1,024 nonzero
centered Q0 coefficients. The test reports a maximum
coefficient difference of one. Their ideal scale-weighted
slot peaks, independently recomputed from `F·q14/(576q0)`,
are approximately `59,653,006.1606` and `59,653,006.2821`.
The archived coefficient result comes from the native test.
The archive contains the comparison summary rather than
every stored word. It supports the public operand gate.
[Pinned diagonal encoding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go#L246-L291)

## Scalar correspondence and error

An independent 90-digit complex calculation reproduced the
local and nominal maxima at every archived checkpoint for
all twenty points in both profiles. The manual trace uses
the stock offset, the same backwards scale recursion for
the cosine and the stock double-angle arithmetic. The
runtime checks `Equal` against the pinned EvalMod output,
including full ciphertext words and metadata. It checks
zero masks at each recorded checkpoint.

The observed levels and scale metadata agree with the
declared sequence from Q13 through Q8, Q7, Q6 and Q5,
followed by the inverse at Q1. On the F24 candidate the
recorded T16 local error is `6.649e-9`. The cosine, compared
with the mathematical map from the actual shifted input,
has local error `0.01021343`. The local errors of the three
double angles are about `1.036e-5`, `3.224e-6` and
`1.989e-7`. The final error is `88.2740`, against `11,388.63`
on the F20 control. This localizes a material discrepancy
before the first angle. T3, T6 and the individual baby and
giant steps have no saved native readouts in this batch.
[Trace source](../../experiments/quantized/stories_b285_scalar_trace_test.go)

## Exploratory multiplier check

Applying the pinned scalar rounding rule at the observed
F24 scales predicts zero multipliers for the leading
baby's T2 and T4 and the next baby's T6. A later T6 scalar
is represented by approximately `−0.698938` in place of
`−0.708382`. This shows a specific quantization mechanism
worth distinguishing from the unobserved powers and giant
joins. A clear calculation using those rounded scalars and
ideal powers still differs from the native cosine by about
`5.81e-3`. It leaves full attribution to a separate check.

The selected profile is rejected on the zero-mask gate.
Fresh candidate encryption, encrypted CtS, producer lineage
and the residual join remain separate. This review ran
the Python replays without new Go execution.

```sh
python3.12 -B -m experiments.replay_b285_scalar_trace
```
