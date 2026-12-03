# Independent review of Batches 134–137

Independent arithmetic, source and evidence checks used the
frozen B132 roster, P47 archive, source hashes and selected
native receipts on macOS ARM64. The reviewers ran their
own exact rational or artifact replays. The fresh measured
packets were executed by the batch runner.

- **B134 width**. A second implementation used exact
  Fraction Clenshaw on 31,680 outputs and independently
  computed the finite differences. It reproduced all 15
  decisions, common dyadic denominators and centered
  bounds. On the passing minimum variant, an offset decoder
  using the observed interval still needs 548 bits. A
  separate finite-difference witness needs at least 505
  denominator bits on a domain allowing one head's gap to
  vary independently. This lower bound concerns the chosen
  polynomial family and a common centered scale.
  [Exact inputs and witnesses](../../benchmarks/batch-134-integer-gate-width.json)
- **B135 panels**. Each reply covers its declared panel
  and every repeated head. The native `MulRelinNew` call
  writes a fresh result, so the second panel consumes the
  same gate. The native real path uses direct Lattigo
  conjugate-invariant arithmetic, with no conversion to
  complex CKKS in the timed circuit. The Go parser checks
  the metadata and roster. The mandatory replay also
  validates every input range in the exact B132 artifact.
  Every timing and wire result holds on
  those frozen inputs. The 4.41% and wire results miss the
  combined target against native real. A known stronger
  pairing was then implemented in B137.
  [Panel frozen contract](../batches/135-feature-panel-spec.md) · [Replay](../../benchmarks/batches-135-137-packed-gate-replay.json)
- **B136 native failures**. An independently reviewed
  antiperiodic fold agrees with the corrected Go table
  loader. The Go mean is placed before the head gather.
  The exact Python final-output oracle adds its summed
  mean later, which is algebraically equivalent. The native
  stage checks measure the inherited Go noise. The phase inventory uses
  unscaled centered coefficient differences. Lattigo
  multiplies these by `t` before message decoding. The
  recorded magnitudes force coefficient wrapping in both
  first failing stages. The exact weighted accumulator and
  mean at Q0 in the wider pilot refute a persistent table
  or tensor mismatch as the explanation for its final
  failure. The first failing stage is an additive head
  gather, before the single-limb public mask. The model
  includes 8,519,680 B of actual allocated diagonal QP
  coordinates and the mask, outside key and packet wire.
  [Initial failure](../../benchmarks/batch-136-nibble-table-fold-pilot.json) · [Wider failure](../../benchmarks/batch-136-nibble-table-fold-wider-pilot.json)
- **B137 paired complex**. A reviewer other than the Go
  author checked the full 2,048 logical-slot mapping, all
  saved scalar and joint witnesses, actual Gomaxprocs/GC
  settings, equal serialized sizes and four paired key
  blocks. Independent exact Clenshaw gives `2.971e-4`
  clear maximum error on the archived operands. The Go
  runner checks every decoded scalar. The raw archive
  contains worst witnesses and totals, so independent
  replay cannot reconstruct each decoded scalar. Imaginary
  gate error contributes `−b d_1` and `b d_0`, which is an
  ideal expansion, with no gate-phase attribution measured.
  Both order strata favor paired complex. Its 9.41%
  comparative gain is local diagnostic CPU. Runtime hashes
  and the actual executable distinguish this artifact.
  A separate B136 file was changed after the B137 binary
  was built and before collection. The active call-path
  files predate the executable. The recorded files identify
  the runtime snapshot and actual executable.
  [Frozen pairing](../batches/137-complex-panel-control.md) · [B137 raw](../../benchmarks/batch-137-complex-panel-control-raw.json)

The four formal statements retain their intended scope.
They cover ideal whole-head cyclic indexing, feature-panel
folding, ideal two-axis selection and its contraction by
weights. Backend refinement, uniform complex error and
security equivalence remain open. Published
word-wise private lookup and complex packing precede the
mechanisms. The surviving contribution is the measured
terminal choice and the independently reproducible limits
of the tested integer approach.
[Formal panel identities](../../Mollu/FeaturePanels.lean) · [Formal selector identities](../../Mollu/NibbleSelection.lean) · [Prior art](../literature.md#batches-134137-packed-arithmetic)
