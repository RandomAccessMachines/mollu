# Batches 158–163 decision

The direct nearest-F10 gain passed all 16,777,216 Stories260K
features at a pre-lookup gap disturbance of `2^-11`. At `2^-10`,
413 features failed and the centered output exceeded the F30
field. A single negacyclic lookup at the existing B157 wide phase
cannot realize the gain on the declared domain. Two antipodal
pairs require different gain sums. The period-32 alternative
also fails for every symmetric integer clip of this table at
degree 16,384. Period-64 F9 fits that degree with total disturbance
at most `2^-13` in the checked finite model.
[Finite envelope](../batches/158-gain-envelope.md) ·
[Clip failures](../batches/160-small-gain-envelope.md)

Keep the coefficient-packed aligned BGV producer. The period-64
profile passed all 1,536 selected phase checks including warmups,
with about `1.01e-7` maximum observed gap error. The unaligned
wide control missed the phase budget on 726 of 768 timed checks
even though its selected BGV residues were exact. The protected
scalar return failed all eight timed gains with two gadget
profiles. Its best median was 1.582 seconds per scalar. The
exact reverse-rounding replay traces the failure to the noisy
lookup output. Close this scalar route.
[Aligned phase](../batches/159-coefficient-gap-phase.md) ·
[Scalar return](../batches/161-scalar-gain-bridge.md)

Use fused trace packing when a consumer benefits from one pair.
It reduced six automorphisms to three at the same two-key
inventory. Against separate traces followed by joining, median
paired diagnostic CPU fell 42.97% for packing and 20.38% for
packing plus the common dot. Both arms produced one 262,144-byte
pair. Fused allocation churn increased 79%. Three uncombined
pairs remain faster to produce when a consumer needs no join.
The independent ring oracle and Lean identity establish the
factorization in the stated algebraic model. Encrypted tests
cover the selected coefficients and sampled phases.
[Fused packing](../batches/163-fused-trace-packing.md) ·
[Independent review](../reviews/batches-158-163-independent.md) ·
[Recomputed results](../../benchmarks/batches-158-163-aligned-gain-replay.json)

Test a single packed coefficient-to-slot conversion and periodic
phasor directly from the aligned base limb. Record actual
centered carries after modulus raise and charge the live prefix,
key switches, layout and both halves of the coefficient map.
Stop if the phasor misses its error budget or its observed cost
leaves no room for the gain and value tail against the 241.8895 ms
composed CKKS control. Lead with the existing CKKS functional
bootstrapping baselines. A distinct fused ingress is useful on
its stated boundary. End-to-end superiority, uniform precision,
peak residency, backend refinement and joint security remain open.
[CKKS comparison](../batches/154-encrypted-projection-control.md) ·
[General functional bootstrapping](https://eprint.iacr.org/2024/1623) ·
[Fourier extension](https://eprint.iacr.org/2026/367)
