# Batch 047 scalar columns for two encrypted square stages

Freeze 2026-12-03 KST at `bb2d8d6b36b4207666359bdc931ce3b3cd484bf1`.
Keep the Batch 046 frozen model, public pixel quantizer, two
encrypted nonlinear stages and ten original rounded integer
outputs. Use the [archived cohorts](../../benchmarks/batch-047-columns-fixture.json).
Pilot rows 96–607 inform profiles. Confirmation rows 608–1631
remain separate. Timing eligibility requires a shared host
reservation. Diagnostic observations retain their label.

## Candidate and controls

Use one ciphertext per original pixel column, with independent
queries in its slots under the same requester key. Encrypt all
64 columns. Although the raw linear map uses 57 columns, the
endpoints of its 24 active squared differences require all the
remaining columns. The global anchor is unnecessary. It raises
the first linear map's nonzero coefficients from 354 to 591.
Compute the active cyclic differences and both learned maps on
the server. Do not move a learned weight map to the requester.

For the standard exact arm, let `T=147457` and write
`U=T*phase(c) mod Q`. On the initial level an encryption of a
centered plaintext polynomial has an integer representative
`U=P+T*e`. Use the standard tensor normalization `T` when
squaring each secret-polynomial component vector. Weighted sums
use exact centered integer scalars. The hidden state has degree
two. Square it after sharing it across output rows, giving
degree four. Use the joint exact output basis and reconstruct
the last score from the total at release.

Real CI-CKKS uses the same pixel columns and raw degree schedule.
Its tensor normalization is one. Align integer scalar weights
and the constant bias to the outgoing scale. If a rescale makes
the scale nonintegral, round the scale alignment multiplier to
the nearest integer and count that error as part of the sampled
contract. Use the original scores in CI to avoid paying for
reconstructing a score it can directly encode. Fit the scale
using the pilot. Sample both arms against the same absolute
0.25 raw hidden and final score limits and the same integer
release. The exact arm requires integer agreement at both
stages. Count the physical arrays and serialized bytes of every
degree-four response. No published rotation, relinearization
or auxiliary P material belongs to either direct arm.

Screen two- and three-prime Q at degree 8192. Include an exact
common-Q comparison and allow the two schemes different scale
choices. Use a keyless three-prime headroom profile and quieter
two-prime variants. Test no drop and final modulus-drop variants
before assessing an early drop. Record the exact prime chain and
level used by every arm. For each arm use two fresh key draws,
one 512-case real batch and one 512-slot batch repeating the
20 frozen extrema. Preserve all failures. Selection uses only
passing profiles, prioritizing transmitted coefficient count,
then median complete pilot time. A matched positive result must
also retain the best passing alternative at common Q.

The strong layout control is the earlier optimized real SIMD
scheme executing the same workload in repeated packed chunks.
Try the largest feasible feature-set geometry before timing a
smaller one. Compare a whole 512-query request on
client preparation, input encryption, both server layers,
output decryption and release. Reuse initialized public maps and
keys within each draw and charge setup separately. Report total
serialized key material, request and response, heap churn,
exact ring geometry, and offline layout separately. No batching
across distinct requesters or secret keys is assumed.

The bounded fresh comparison uses four new key blocks and two
distinct 512-query observations per block. Warm up each profile
on the frozen extrema. Pair by key-block index and consecutive
input block, using ABBA orientation for a two-arm comparison.
At least 5% lower paired median complete time and a lower
serialized footprint define a practical improvement against
each qualifying stronger CKKS alternative. A configuration
loses eligibility if any selected lane is missing, nonfinite,
outside its gate or wrongly rounded. Certify modulus geometry
and fixed-level phase semantics separately from measurements.

## Adaptive codec comparison

The first sparse CKKS pilot beats full-slot BGV on time. Keep
that negative observation. Compare an equal requested-width
BGV codec that constructs the messages in
`Z_T[Y]/(Y^m+1)`, with `Y=X^(N/m)`, then expands the
small NTT across unchanged full-ring encryption slots. At
client release only, average the already decrypted phase within
each root fiber. Decode the resulting small ring with the
same scale and centered CRT rule. Every emitted ciphertext
and server tensor still has physical degree N.

Differentially test sparse NTT expansion against the ordinary
full transform of the same embedded coefficients. Test root
averaging against full INTT followed by coefficient projection
on realized modular words. Compare sparse BGV against both
passing sparse standard CKKS and a one-drop standard CKKS
control. The latter may remove the original wire difference.
An intermediate CKKS input scale may improve the precision
margin at fixed two-prime Q, so test a public fractional-log
scale in the pilot before freezing the final pair. Any other
layout or numerical failure receives a separate recorded
disposition.

### Frozen fresh comparison

Freeze after the separate adaptive pilot and before observing
fresh ciphertexts. Arm A is `bgv-108-drop-sparse`, B is
`std-116-s25-drop-sparse`, C is `std-116-s25-sparse`, and D is
`bgv-116-drop-sparse`. Use the order ABDC, BCAD, CDBA, DACB.
Every arm consumes the same archived images, with independent
keys and masks. B and C differ only in their terminal drop
policy and have the same ordered Q and no P as D. Both schemes
use the standard negacyclic ring for these controls. Compare
A/B, A/C, D/B and D/C separately. B is the footprint-matched
control, while C was the faster standard control in the pilot.
Keep B or C as a qualifying comparison only if it passes every
fresh warmup and timed gate. The 5% and smaller-byte criteria
from the original protocol still apply. The four packed max-width
pilot configurations fail the extrema contract. Preserve those
screens rather than adding their timings to this result.

### Stronger control after the two-prime gate failure

Both two-prime standard CKKS arms fail fresh extrema warmups.
Keep these outcomes. A second check reuses the same 512-query
groups under new keys and is labeled a targeted diagnostic
follow-up on the previously used inputs. It introduces no
weaker accuracy criterion or new comparison data.

Freeze a standard CKKS control with precisely the two ordered
BGV-108 primes followed by 65,537, with P empty. Set the input
scale to 2^30. Drop the 65,537 limb after the first stage and
keep both remaining limbs at output. At the hidden boundary
the scale is approximately 2^44. This instantiates the exact
same ring and sampling assumptions with a divisible higher
input modulus. Verify the native parameter creation and the
actual prefix before using the implication. Include the passing
sparse CI-128 early-drop profile as the independent real-ring
control. If the new standard arm passes the archived pilot
and extrema, time A=`bgv-108-drop-sparse`,
B=`std-124-prefix-early-sparse`, C=`ci-128-s38-early-sparse` in
order ABC, CBA, BCA, ACB. Keep the two fixed 512-query groups
per fresh key block and the same warmup. Report A/B and A/C.

For ordinary RLWE samples, reduction from the higher modulus
to the lower projects the uniform pair and the noisy affine
phase distributions exactly when the smaller modulus divides
the larger. Apply it coefficientwise to the same standard ring.
The standard prefix control therefore permits a conditional
ordinary security comparison. It neither establishes a concrete
security level nor identifies security across the real subring.

Keep a separate wrapping witness. In a constant-query batch the
ideal output embeds as one constant coefficient. Use two archived
extrema with score nine values −15,999 and 95,662. Any one public
center can fit these two constant values in a centered window for
the raw degree-four scale only if their gap times the fourth
power of the scale is less than the input Q. At the two-prime
standard scale 2^25 the condition fails. Measure both constant
cases outside the latency comparison.

### Reviewer-requested equal-footprint control

After reviewing the prefix follow-up, widen both CKKS input
primes to the 60-bit class without changing their count or
the one-limb output. Set the exact input scale to 3·2^24.
Use the sparse standard and real encoders, both raw squares,
and a single final drop. The fourth-power scale leaves a
centered width near 207,126, which can fit the exact 111,661
constant-batch gap. BGV and CKKS still serialize the same
number of limbs under this intervention. Use the same pilot
and validation groups with new keys. If both wider profiles
pass pilot, time A=`bgv-108-drop-sparse`,
B=`std-120-s25p58-drop-sparse`,
C=`ci-120-s25p58-drop-sparse` in ABC, CBA, BCA, ACB order.
Evaluate latency and byte targets independently. This
preserves the earlier exact-prefix comparison and can
supersede any general two-prime footprint claim.

## Frozen arithmetic targets

Write `squareTwo(t,[a,b,c])` as the five coefficient words
`t*[a²,2ab,b²+2ac,2bc,c²]`. Evaluating it at secret `s`
equals `t*(a+b*s+c*s²)^2`. The normalized theorem multiplies
the five evaluated output words by another `t` to obtain
`(t*(a+b*s+c*s²))^2`. This is the exact tensor used by
the second direct stage. For the rounded terminal drop,
freeze a second theorem. For finite power indices `i`, if
`q*after_i=before_i-remainder_i`, then
`q*(t*sum_i after_i*s^power_i) =
 t*sum_i before_i*s^power_i - t*sum_i remainder_i*s^power_i`.
The condition applies to exact integer polynomial representatives
and their reductions. It leaves the representative bound and
the backend choice of signed residue as separate obligations.
A separate bound for the normalized
BGV phase takes a coefficient-domain supremum `B` for each
input, a bound `2B` for the server-formed differences and
`||xy||∞ ≤ N ||x||∞ ||y||∞` for negacyclic convolution.
Evaluate the two row envelopes with exact integer arithmetic,
and use centered no-wrap at the required output prefix. If
counting output modulus dropping, add separately the rounding
terms weighted by the powers of the secret. The no-drop bound
does not already prove the smaller returned modulus or a
uniform CKKS guarantee.

Keep ordinary attack screening separate from comparability of
coefficient and real subring assumptions. Both arms expose one
independent symmetric sample per pixel column under the same
secret. The wider slot occupancy does not multiply the number
of ring samples. No decryption to the evaluator belongs to the
protocol. [CryptoNets §3.3](https://proceedings.mlr.press/v48/gilad-bachrach16.pdf) ·
[BGV](https://eprint.iacr.org/2011/277) ·
[Real CKKS](https://eprint.iacr.org/2018/952)
