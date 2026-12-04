# Batch 278 · Independent scale and CtS review

The exact replay at `4ef49d65b81f18baa2983dde869422b95e6825dd`
reproduced the archived scale receipt. A separate closed-form
calculation reproduced all 132 ordered guard records for the
six declared scales. The exact QP product agrees and its binary
log is approximately 421.996679. This is the ordinary table
screen. [Frozen protocol](../batches/278-short-scale-spec.md)
· [Scale receipt](../../benchmarks/batch-278-short-scale.json)

For the short cosine, let `T` be its output scale before the
three double angles and `Sⱼ` the scale of the rescaled Chebyshev
power of degree `j`. The four ordered accumulator scales in
units of `T` are

```text
q9 q10 q11/(S16 S8), q9 q10/S16, q9 q10/S8, q9.
```

They use powers `4,2` in the first baby and `6,4,2` in each
remaining baby. For the inverse, let `Uⱼ` be its monomial power
scales. The leading block splits once more, yielding five
accumulator scales in units of `F`.

```text
q2 q3 q4 q5/(U8 U4 U2), q2 q3 q4/(U8 U4),
q2 q3/U8, q2 q3/U4, q2.
```

Comparing exact eighth powers gave no ties. Both stages pass
only at exponents 18, 19 and 20 within the roster. At exponents
21 and 22 the inverse first rejects the `x` term in baby zero.
At exponent 23 the cosine first rejects `T4` in baby zero, so
the inverse result there is conditional. The exact simulation
of the executable giant order matches the target scales. These
checks concern the scale schedule. Ciphertext precision and
constant encoding in the scalar stage remain untested.

The public CtS receipt SHA-256 is
`15e56514a75332b46ef1d9d6e41fc065c31857f472779b93a0790c3011ab3111`.
It records zero in all `16·15·16384` Q words and all
`16·16384` P words at each tested low scale. The stock gain
is `F/(18q0)` and the single factor uses encoding scale `q14`.
The largest observed public slot magnitude times that scale
is about `1.51e-6` even at the largest tested low scale. The
probe's fixed default scale `2^23` preserves the actual low
profiles' encoding precision of 53 bits and one-prime rescale.
The same probe at gain parameter `2^55` yields nonzero words
in both bases. [Public test](../../experiments/quantized/stories_b278_public_cts_test.go)
· [Pinned matrix encoding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go#L163-L216)

Every term in the pinned linear evaluator multiplies its
encoded diagonal, including the unrotated term. Repacking
uses the result of that transform alone. The encoded bank
thus removes dependence on the input at fixed metadata.
No common scalar output could meet the `5e-4` gate for both
`e=−1` and `e=1`, whose target values differ by `4√2−2`.
This rejects the tested stock gain placement with this modulus
geometry. Alternative gain placement and the reduced-energy
modulus candidate require separate checks. No native rerun,
security estimate, or performance measurement was made for
this review. [Pinned diagonal evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go#L349-L370)

```sh
python3.12 -B experiments/stories_b278_short_scale.py \
  --check benchmarks/batch-278-short-scale.json
```
