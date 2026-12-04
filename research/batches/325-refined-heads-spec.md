# Batch 325 · Frozen headwise residual refinement

Frozen 2026-12-04 KST from `05079675e152bb14fd3e96013588897e5dca43c0`
after the B324 precision observation that the original F22 energy
can serve the high-precision numerator. This test changes which
owner operands are reissued. Keep the exact B266 F10 gain, F12
difference and F22 offset as the shared residual and energy
producer. Keep the original prepared and model B265 transport
gates and open chart. The only normalized-output change is the
numerator fed to the ideal inverse of that original energy. Use
the fitted and model B275 gates and allow the full independent
real inverse perturbation `±3/25000`.

For each of the 256 public subsets of eight heads, compare these
six rules. (1–4) Refine gain precision by one, two, three or four
bits on that subset and retain every original F12 difference.
(5) Refine gain by one and difference by one on the same subset.
(6) Refine gain by one on all heads and difference by one on the
subset. Use nearest-even integer quantizers. Leave the merged
F22 offset untouched in every candidate, multiplied by the
public power of two as the numerator scale rises. Recover that
numerator from the low residual plus exact correction on the
changed heads, using the original product as its subtraction
term. Keep the full F11/F13 with its own fine offset as an
external positive control. The all-shared condition and an empty
head subset give explicit lower-precision controls.

Use rows 0–7 to admit and pick a candidate. Rank robust calibration
passes first by the number of reissued right head panels, then
number of extra product coordinates, then reissued gain seed
heads, then numerator bits and a deterministic roster/mask tie
order. Apply the frozen choice to held rows 8–31. Report the
all-32 frontier separately as a retrospective diagnostic.
Check the two-sided integer admissible bands using rational
dyadic inverse endpoints. Record worst fitted and model errors
with interval enclosures and the offending coordinates if a
nominee fails. Set no public selector from held or secret data.

The gain-only correction replaces an old product
`g₁₀ d₁₂` by `(2^k g₁₀ + Δ_g)d₁₂`, with
`Δ_g = RN(2^(10+k) g) − 2^k RN(2^10 g)`. A shared offset has
no new operand coordinates. Count reissued right words and gain
seed words independently. A correction costs one additional
scalar product per affected head, query and feature in the
frozen direct difference-of-products schedule. Reuse the initial
product before its head fold. Grant ideal regrouping and shared
keys for the first byte screen. At N8192 and N4096 price both
the existing expanded panel frames and an optimistic compact
gain/offset seed frame at B266’s F22 single-field Q geometry.
Retain the two B265 reply states in this wire comparison, and
charge an extra Q1 output separately if the higher-precision
numerator must also be sent. The nonlinear normalization stays
outside the measured B265 transport boundary. The compact
grant provides no masks, slot expansion, lowering repair or
downstream encrypted inverse. Apply such a grant symmetrically
when assessing an incumbent with the same owner input policy.

Stop before native timing. If fewer right words pass, identify
the concrete slot expansion and phase qualification required
to test that path. All-row numerical survival alone does not
promote the already rejected B266 early-drop geometry.
[B266 transport model](266-bgv-row-pair.md) ·
[Fitted join](275-rms-reference-join-spec.md) ·
[B323 exact reference](../reviews/batch-323-independent.md)
