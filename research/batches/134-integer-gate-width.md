# Batch 134 · Exact width of the packed integer gate

Protocol frozen 2026-12-03 KST at the B133 handoff `6dff150`.
Evaluate the archived B089 degree-47 odd Chebyshev gate with
normalized B132 input gaps rounded to `g ∈ {9,10,11,12,13}`
fractional bits and coefficients rounded to `b ∈ {16,20,24}`
fractional bits. Round to nearest with ties to even. Run the
complete eight-head, 64-feature fold including its mean term on
the 32 B132 query pairs and the disjoint warmup. Compare against
the archived binary64 references as exact rationals at `1/2000`.
Record every `(g,b)` arm, including accuracy failures.

Export the smallest common dyadic denominator for the exact
outputs of each arm, the actual largest absolute numerator with
that denominator, and the minimum odd centered modulus that
can carry all those numerators. An executable integer
counterexample is decisive against a smaller single centered
port that uses this exact normalization. The test compares the
exact projected output, including cancellation across heads.
The width claim applies to this finite representation and the
sampled polynomial. It requires one common output denominator
and exact server arithmetic with no intermediate recoding.
Separate denominator planes, approximate readout, changing the
polynomial, and paid intermediate rounding are separate designs.
No modulus-security claim comes from a plaintext capacity count.

Assess the closest modular and approximate fixed-point methods
separately. A working recoder must consume only the stated
encrypted gap and unary operands. Its arithmetic and material
must be charged before comparing against B132's 32-query CPU
packet. Stop this branch at the exact width screen if the
selected family requires substantially wider centered outputs.
[Gate and operands](132-terminal-packed-ckks.md) · [Existing integer cut](129-rounded-value-weights.md) · [Focused fixed-point arithmetic](https://arxiv.org/abs/2611.32157v1)
