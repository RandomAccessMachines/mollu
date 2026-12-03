# Batch 162 · One protected torus pair for the three dot groups

Frozen on 2026-12-03 KST at `7d07bcc` after the B159 measured
phase conversion and the B161 scalar feasibility screen. The
next serious contender is a vectorized functional evaluator
on a ring ciphertext. It should consume all 256 gaps in one
ring pair. Avoid pricing three full packed bootstraps solely
because the coefficient dot issuer has three groups.

Keep the B159 coefficient input and the 112, 112, 32 group
sizes. Use one common realized Q0 result for each original
dot group. Compare the separate successful aligned conversion
with one physical packing, using the same encryption material
and output numbers. Use `t=70368744570881`, `q0=2303098641060364289
=32729*t+40`, and the original Q1/P0. This new prime keeps the
logical 64-unit turn, and makes the remainder divisible by eight.

In group `j`, shift by `X^(−7)` so the target indices are
`16*s`. Apply the three unnormalized trace butterflies
`c ← c+σ_(1+N)c`, `c ← c+σ_(1+N/2)c`, `c ← c+σ_(1+N/4)c`.
Only coefficients at indices divisible by eight survive, each
multiplied by eight. Shift this result by `X^j` and sum the
three ring ciphertexts. In the retained output, exact target
`m_j` sits at index `16*s+j` with BGV lift `8*m_j`. The three
classes isolate their unrelated cross-coefficients. They remain
internal and would need selection before client release.

Use public integer scale `−5 = −40/8` on that packed phase
before proportional rounding to the torus. For `q=k*t+h*r`,
if `t*u ≡ h*m+t*E mod q`, then `−r*u ≡ k*m−r*E mod q`
because `t` is invertible mod q. This cancels the trace factor
in the signal and avoids an inverse-of-eight multiplication of
the error. Freeze this as `Mollu.AlignedTorus.trace_alignment`
with integer parameters and explicit `IsCoprime t q`.

First test N=1024 with six logical queries covering three small
groups. Run a full N=16384 diagnostic with three fresh key draws.
Reuse actual dot ciphertexts inside a
paired block. Require exact modular BGV target `8*m mod t` for
the combined polynomial and `m mod t` for the original groups.
Both must satisfy the B159 `2^-13` pre-lookup phase budget for
all requested views. Count common dot cost, conversion cost,
ring-pair bytes and active keys separately. The combined arm
uses three types of Q0 Galois keys and nine automorphisms, plus
monomial shifts. The comparison measures a conversion and a
prepared functional input. The subsequent packed bootstrap,
target evaluation layout and secure release stay open.
[Trace to a coefficient subring](https://eprint.iacr.org/2024/153) ·
[Source phase](159-coefficient-gap-phase.md) ·
[Packed functional bootstrapping](https://eprint.iacr.org/2026/367)

## Additional two-step arm frozen before execution

Independent review noticed that three groups only need three
distinct residue classes. Stop the same trace after the first
two butterflies and keep disjoint classes modulo four. The
phase multiplier becomes four, and the alignment scalar is
`−10`. The other coefficients of each residue class cannot
contaminate the selected target for a different group. Check
the actual trace residual because all sources still contribute
error at every index. Keep the three-step arm as a control.
Use cyclic order across the separate, three-step and two-step
arms. The resulting candidate uses six automorphisms and two
active Galois keys, and has identical ring-pair size. The phase,
accuracy, proof and material boundaries above hold with four in
place of eight for this arm.

## Outcome

The original implementation moved the group-specific shift before
projection. This sent all output support to class zero. Two wanted
classes were erased and unrelated terms contaminated the original
class-zero targets. The corrected code separates the common
`X^-7` shift before projection from the `X^j` shift after it.
The corrected eightfold and fourfold paths pass all selected
coefficient and phase checks. The diagnostic conversion medians
are 2.490 ms for separate pairs, 12.834 ms for trace-eight and
8.773 ms for trace-four. The packed arms emit one 262,144 B raw ring
pair instead of three totaling 786,432 B. They add active keys
and conversion work and only reduce protected computation when a
consumer can use the packed input. Retain the stronger trace-four
comparator for fusion.
[Initial rejected run](../../benchmarks/batch-162-preshift-rejected-full.json) ·
[Corrected full run](../../benchmarks/batch-162-packed-full-raw.json)
