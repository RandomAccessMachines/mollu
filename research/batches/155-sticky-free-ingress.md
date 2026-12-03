# Batch 155 · A smaller exact gap carrier

Frozen 2026-12-03 KST at `535b7c973c7020fa756d3f4fee2dd8b52d602993`
before the full model sweep. B153's F40 gap does not fit the F30
plaintext field. Quantize the separately held Q/K projections of B154
to nearest even on a coarser public lattice. Test equal fractions of
12, 13, 14, 15 and 20 bits. Keep the B152 coefficients, half-bin
origin, F13 values, nearest-even rules and `1/2000` peak output gate.
Scan all 262,144 pairs and all 64 projected features. Compare integer
numerators against the pinned binary64 model with an exact fallback at
the gate. Independently recompute the exact worst feature in each arm.
Treat a changed address as an observation and gate on the actual
feature contract. Select the narrowest passing equal-fraction profile
that fits centered in the realized `t=3,065,085,953`, if one exists.

For F40 word `w`, write `a = w+2^45`, `j = a div 2^30`, and
`r = a mod 2^30`, with Euclidean remainder. Bits above the sticky
segment are given by `j`. If the exact dot has at most 30 fractional
bits, `r=0`. The nearest-even rule in this case uses just `j` and
the parity of `j div 2`. Use exact boundary examples to separate
quantized-input success from dropping sticky from an existing F40
ciphertext. Unreduced synthetic integer gaps and observed model
features have different scopes.

Even with a centered gap that fits one field, a field inverse of a
power of two applies exact modular division. It does not recover a
rounded quotient. For the selected spacing, count roots forced on a
positive constant plateau of the composed B152 gain by the complete
integer interval contract between the smallest and largest observed
gap. Use the exact table to verify a different value at zero. Pin
the modeled degree and multiplicative depth using field root bounds.
Count distinct residues and state where the bound excludes sparse
reachable inputs, approximate output, bit-prepared inputs and
alternative functional bootstrap. Run an encrypted producer only if
the narrow profile and a concrete extraction circuit both survive the
bound and the measured CKKS budget. Keep conventional prime-power
digit extraction as prior art with a distinct plaintext algebra.
[Existing digit extraction](https://eprint.iacr.org/2022/1363) ·
[Polynomial evaluation for BFV](https://eprint.iacr.org/2023/1304) ·
[F30 table](152-round-free-f30-grid.md) ·
[Raw selector bound](146-raw-selector-depth.md)

## Specification correction before testing the revised rule

The first exact check rejected the proposed zero-sticky threshold at
F12 per operand. Preserve the statement above as the initial hypothesis.
An F`b` gap integer `z` produces `w = 2^(40−b) z`, so an arbitrary
such word has zero sticky remainder only when `b ≤ 10`. For `b ≥ 10`,
the equivalent rule tests the lower `b−10` bits of `z`. The same F12,
F13, F14, F15 and F20 profiles, acceptance gate and full-field
depth probe stand. The correction changes the bit-window claim and
does not change any lattice input or desired output.

## Outcome

| Q/K fraction bits | Centered fit in current field | Failed features | Maximum outward error |
| ---: | --- | ---: | ---: |
| 12 | Yes | 637 | 0.0007597614 |
| 13 | Yes | 9 | 0.0005956105 |
| 14 | No | 0 | 0.0004797550 |
| 15 | No | 0 | 0.0004656456 |
| 20 | No | 0 | 0.0004525219 |

None of these equal-fraction choices offers both accuracy and
centered field capacity. For example, the F26 gap words `65536`
and `65537` have the same upper word for F40 half-bin extraction.
The smaller rounds to zero and the other rounds to one. At a
synthetic three-head difference of `8192` each, the output
separation is `3/2048`, greater than twice the feature allowance.
At F26 the corrected implementation still needs 16 sticky bits.

The hypothetical wider field at the first accurate F14/F14 profile
is 9,841,868,801. On the complete integer interval from the finite
profile, its positive constant tail forces 1,699,611,149 distinct
roots of the gain polynomial minus the plateau value. Zero lies
off the plateau. Lean's catalog-independent degree bound gives
31 product layers for this exact scalar interface. Restricted
reachable inputs, approximate functions and other representations
remain separate. [Grid and witnesses](../../benchmarks/batch-155-coarse-ingress-grid.json) ·
[Proof targets](155-ingress-theorems.md)
