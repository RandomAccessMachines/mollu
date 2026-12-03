# Batch 214 · Coefficient contraction and final three-component lowering

Frozen 2026-12-04 KST against `ff0f9b57a479f20fe8f7ad69085c89bfced906a8`.
The executable target is the prepared coefficient-domain weighted
sum. The upstream encrypted lookup and conversion into its coefficient
layout require separate tests and accounting.

## Selected coefficient

For positive head count H and F feature blocks, work in
`Z[X]/(X^(H F)+1)`. Place a head gain `a_h` at position `h` for
`0≤h<H`, with zero in the rest of the polynomial. The value
polynomial places `b_(f,h)` at `H f + H − 1 − h`. For every feature
`0≤f<F`, the coefficient at `H f + H − 1` in the product equals
`Σ_h a_h b_(f,h)`. Prove this for the same negacyclic coefficient
definition used by `lower_integer_phase`, including the absence of
wrapped terms at each selected coordinate. The native specimen has
eight heads, 64 feature blocks, and degree 512. Unselected
coefficients have no independent release claim.

## Centered degree-two lowering

Let `P>0` be odd and let all vectors be integer coefficients of
negacyclic polynomials. Write the degree-two phase as
`u_0 + u_1 s + u_2 (s*s)`, and suppose it is congruent modulo `P Q`
to `P v + e`. Use the canonical centered representative `rho_i`
of each vector `u_i` modulo `P`. Prove coefficientwise that

```text
P | e - rho_0 - rho_1 s - rho_2 (s*s)

phase((u_0-rho_0)/P, (u_1-rho_1)/P, (u_2-rho_2)/P)
  ≡ v + (e-rho_0-rho_1 s-rho_2 (s*s))/P (mod Q).
```

No component of the remainder phase can be omitted. The definition
uses the integer negacyclic product and exact divisibility before
division. A native correspondence check must establish the scale,
representation, realized phase and centered remainder convention.
Any subsequent relinearization adds its own residual.

In the prepared two-input BGV tensor, an earlier gain residual `E`
in the phase `P (t^-1 J + E) + eta` contributes through `D E +
t E e_D` inside `v` for a value phase `t^-1 D + e_D`. The local
gain residual contributes through `eta (D + t e_D)` in `e` when
the canonical value phase is issued on the whole `QP` basis.
Thus the last lowering applies after the selected coefficient
contraction. It supplies no suppression of `E` and no probability
bound for either source. The earlier unit-error guard and the
two-unit failure remain distinct from the last step.

The placement of a contraction in one coefficient follows a known
coefficient-packing method. The new check concerns this layout and
its final error phase with two encrypted operands. [Cheetah §1.1.2 and §3](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf) ·
[Centered representatives](../../Mollu/TraceSchedule.lean) ·
[B211](211-factored-noise-maps.md)
