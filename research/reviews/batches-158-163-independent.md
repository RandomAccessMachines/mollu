# Independent review of the aligned and packed gain work

Independent replay regenerated the B158 table and the B160
finite witnesses. Full F10 width passes with a `2^-11`
input envelope. The shorter clip fails its finite accuracy
gate. The lower caps are ruled out by two exact features and
the larger caps by a signed alias already present at zero
disturbance. A period-64 F9 lookup meets the finite feature
gate at `2^-13` total disturbance. This total concerns the
whole protected gain input and requires more than B159's
pre-lookup phase alone.

The reviewer reconstructed all 256 coefficient dot jobs from
the independent unary F20 operands and verified the 112, 112,
32 grouping and selected convolution coefficients. Exact checks
recomputed the primality and split conditions, centered residue,
aligned signal and proportional coefficient rounding for the
peak observations. The (t^{-1}) physical phase convention
agrees with Lattigo's source. Alignment gives a statement about
the selected coefficients and the recorded deployment key.
The data gates established here are arithmetic and sampled.

The quarter-turn signed LUT replay agrees on every relevant
logical index. The scalar arm uses a favorable small binary
source key. Its LWE secret is related to the TFHE GLWE key and
is separate from the full B159 deployment distribution. The
native periodic return scale `−q mod t` agrees with exact
rounding for every timed and warmup observation. This rejects
the measured scalar method on precision and cost without
confusing the reverse-modulus semantics with the noisy PBS.

The original packing misplaced the shift and erased the two
nonzero residue classes. The initial fused variant likewise
twisted the common `−7` shift even though it must occur inside
the trace. Both initial runs are preserved. Independent exact
ring checks validated the corrected shifted trace and the
three-automorphism expression at all coordinates in several
degrees including 16,384. Two distinct key identities suffice.
Three groups need only classes modulo four. The two- and
three-step trace arithmetic is valid only in the declared
selected-coefficient comparison. Unselected phase and output
release still matter in a full pipeline.

The independently replayed paired ratios are 0.570287 for
packing and 0.796200 for the dot plus packing. The corrected
fused arm increases median allocation churn by about 79%.
Both packed arms have the same ciphertext and key payload.
These four paired CPU observations are diagnostic.

The current evidence favors a packed continuation on the
common RLWE base limb. Lifting that limb can expose integer
carries before a modular function is evaluated. An accurate
mod-one phase alone gives no small carry bound. The next
experiment must record actual carry support, scale and every
key switch, and charge coefficient-to-slot conversion, gain,
value multiplication and final projection. Distinct source
and output key relations and concrete security remain open.

The actual selected layout has 160 coefficients in the first
half and 96 in the second. There are 16 collisions before
shifting the second half. A shift of 3 in natural order, or 512
under the B021 bit-reversed output convention, separates the
masked sets. Revalidate the map on actual slot output before
using a single nonlinear evaluation. For a degree screen,
the alternating periodization of the centered logistic at
half-period 32 gives a positive odd sine series with terms
`(2π/32) sin(mπg/32)/sinh(π²m/32)`. For odd `m`, the sine
term is a signed Chebyshev polynomial in `sin(πg/32)`.
Degree 39 has a clear truncation and periodization estimate
near `5.01e-6` on `|g|≤19`, before rounding or cryptographic
error. This exploratory calculation has no encrypted or
uniform numerical certificate.
[Raw scalar bridge](../../benchmarks/batch-161-scalar-gain-raw.json) ·
[Raw fused comparison](../../benchmarks/batch-163-fused-full-raw.json) ·
[Fourier-extension baseline](https://eprint.iacr.org/2026/367)
