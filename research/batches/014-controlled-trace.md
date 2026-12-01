# Batch 014 · Controlled Trace freeze

Frozen against Mollu `00bad592d33ea5e316fc638535373898207894d3` and Lattigo
v6.2.0 on December 2, 2026 KST. The full fixture uses N=32768, 128 complex
slots, the existing 17 ordered Q limbs, P0=72057594038321153 and P1=786433.
Primes and CRT products are exact integers. The small arithmetic fixture
uses N=256 and 32 complex slots. The existing one-prime post-Trace suffix
and two-diagonal application must return level 2 at scale 2³¹. The gate is
maximum absolute complex projection error at most 2e−4.

## Arms and invariants

In each independent key block, form exactly one pre-Trace ciphertext from
the existing low bridge and asymmetric grouped return, ending before Trace.
All arms start from the same coefficients, full ordered Q, dense secret,
scale and NTT/packing flags. Normalize by the inverse of the gap in R_Q.
Each arm applies the same sequence to its own successively updated inputs.

| Arm | Basis and decomposition | Switch and key material |
| --- | --- | --- |
| A | P0, native singleton | Pinned native automorphism and rows |
| B | P0P1, native width two, nine rows | Pinned native automorphism and rows |
| C | P0P1, exactly the nine B groups | Exact integer lifting/lowering on B's realized rows |
| D | P0P1, 17 singleton rows | Exact lift and lowering |
| E | P0P1, existing 14-row cap-valid greedy partition | Exact lift and lowering, sharing matching rows with D |

All switches go from s to σ⁻¹(s) before applying σ to both components.
For C verify the actual row phase against P times s only on the assigned
Q indices. The error equals a single bounded coefficient integer across
Q and P. Importing B's rows into C is a test-only exception to the
sufficient product screen. The generated-key path retains that screen.

Initialize u₀ = gap⁻¹ φ(c_pre) in R_Q. Compute u_{j+1}=u_j+σ_j(u_j) using
an independently signed coefficient permutation. Require iteration-specific
residual identities, agreement with pinned Trace for native arms, and
agreement of the final independent intended reference with the coefficient
projection. Require E_{j+1}=E_j+σ_j(E_j)+ε_j in R_Q, where ε_j is the
newly switched and permuted phase minus the permutation of the actual
current phase. On the same B input, compare its native and exact
accumulators and both lowerings to separate the observed arithmetic
conventions. Malformed metadata, a broken exact identity, or nonfinite
arithmetic fails the run regardless of the finite precision classification.

Record exact group products, realized centered digit maxima, row error
norms, local and cumulative modular sup norms, rounding remainders or
their proved bounds, transforms, key IDs, and scratch scope. Continue
the arms with the same one-P suffix and projection. Validate E's actual
upstream bridge/return in a two-cycle replay at the same scale, dropping
back to level zero before cycle two.

## Measurement and stop rules

One small test and one full-size pilot precede three independent full-size
confirmation key blocks. Keys and encryption use fresh system entropy with
the stated samplers. The input signal vector is deterministic. Time D/E
only after both pass the same numerical contract. Preallocate evaluation,
warm each path once, and take four paired Trace timings in ABBA first-arm
order in each key block, reversed on alternate blocks. Record key blocks,
order, samples, allocation and GC, and the descriptive distribution.
The same-basis D/E timings exclude key setup, trusted diagnostics, and
the suffix. A is an accuracy control at a different basis. Stop at the
fixed sample count, using two Go threads and an exclusive heavy-work window.

## Frozen formal interfaces

- `Mollu.TraceExact.centered_representative_unique`. For integers p > 0
  and lifts a, b in the signed interval (−p < 2a < p and −p < 2b < p),
  if p divides a−b then a=b.
- `Mollu.TraceExact.lower_phase`. In a commutative ring with the image of
  P a unit, if U₀+U₁s=P·v+e, then the lowered phase is
  v+P⁻¹(e−ρ₀−ρ₁s) for the two chosen component remainders.
- `Mollu.TraceExact.propagate_step`. If the switched phase is σ(v)+ε,
  the actual update v+σ(v)+ε and intended update u+σ(u) give the additive
  residual recurrence for any additive map σ.

The proof interfaces need concrete tests of the residue arrays and the
decomposition and centering contracts. The observed mechanism is
supported if B and C fail across key blocks, the controls eliminate an
observed lowering/lifting difference on the same inputs, D/E pass, and
digit magnitude tracks those local outcomes. Boundary differences can
still exist. A passing finite cap-valid fixture cannot make the
sufficient screen a necessary correctness condition.
