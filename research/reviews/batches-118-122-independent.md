# Independent review of Batches 118–122

Reviewed on 2026-12-03 KST in a separate agent context.
The review independently parsed raw ciphertext-phase
records, compared fixture/source/executable hashes and
recomputed the selected outputs. The expensive encrypted
experiments ran once in the implementing context.

- B118 uses the pinned positive phase `b+aS`. The blind
  rotation orientation, six-lane indexing, unsigned rounded
  component division and Trace order agree with the public
  implementation. All 160 selected-stage words replay.
  Runtime counts supply the rest of the even coefficients.
  The redundant arm wraps four times with its first chart.
  It also fails on the other 16 packets. No replacement saves
  equivalent computation. [B118](../batches/118-server-gap-gadgets.md)
- B119 replayed 240 selected-stage words, 120 radix
  recompositions and all key identities. Both wide arms miss
  the same four packets, including with fresh randomness.
  The fresh redundant pair passes even when the held-out
  carry is noncanonical. The half chart removes the original
  wraps. The larger quotient bank fails to rescue the same
  consumer and its own arithmetic noise alone cannot be
  inferred from the final residual. The weighted top lane
  has zero intended signal modulo `2^64` at the `10×3`
  output gadget. Removing it would save one Trace per
  quotient and leaves five noisy lanes to qualify.
  [B119](../batches/119-gap-row-noise-isolation.md)
- B120 satisfies all 360 modular constant-phase recurrences.
  Shared input and normalization are byte-compatible across
  arms. The fine and early-fine arms agree on all first-five
  residuals because they reuse the realized keys. Their
  scalar medians do not account for the full-ring consumer
  error. The exact propagated error counts corroborate the
  Trace contribution without a statistical independence
  premise. The local phase diagnostic was reevaluated
  deterministically outside timed work.
  [B120](../batches/120-trace-noise-placement.md)
- B121 uses negacyclic geometric cancellation in a
  commutative ring. It requires every monomial equation.
  The coefficient conclusion requires an additive map into
  `ZMod (2^w)` with `r≤w`. It does not establish an
  obstruction for sparse reached phases, nonlinear circuits,
  modulus changes, or an implementation's error.
  [Frozen statements](../batches/121-extractor-targets.md)
- B122 independently reproduced 768 feature evaluations,
  including a comparison using the exact phases of other
  heads before the single final decode. The clean control's
  maximum projected error is below `0.000314`. Full and
  guarded inherited phases miss 184 and 171 feature tests,
  respectively. This is a substitution of one sampled head
  per case. All other heads and the value action are exact.
  It diagnoses this direct handoff and supplies no lower
  bound for deliberate future error correction.
  [B122](../batches/122-strided-value-screen.md)

The source publishes a short-to-ring binary BSK. The newer
bank variants are separately realized under the same key
pair. Trace keys encrypt automorphic ring secrets under
the original ring secret. The scheme-switching bank encodes
the original ring secret in GGSW form and the experiments
continue to accept fresh encrypted square and cube digits.
The scalar-row arms additionally receive one or three GLWEs
of the same gap at declared scales. No conditional accuracy
result in these batches proves a joint security reduction.
The verified lower bound is mathematical. The operating
schedule, redundancy and switching use established TFHE
primitives. No novelty claim extends to those ingredients.
[CBS antecedents](../literature.md#batches-118122-gap-conversion-and-linear-extraction)
