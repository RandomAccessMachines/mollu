# Batch 185 · Small-base transport and late gathering

Frozen on 2026-12-03 KST at `1d27119` before the executable
screen and Lean proof. Keep B154's separately encrypted Q/K
operands and the projected F13 values for 32 two-token pairs.
Deliver all 256 gains through the B168 encrypted value product
and weighted release, with the same head-zero feature semantics
and `5e−4` final error gate. The paid B168 control is 64,493,158
serialized key bytes and 206.968 ms of diagnostic median process
CPU. Use this cost as an early admission budget. [B168](168-shared-weighted.md)

## Candidate

Start with the B166 aligned low phase at degree 16,384, modulus
`q = 2303098641060364289`, and secret weight 32. Set the
transport prime `q'` to the smallest prime at least `2^26`
that is 1 modulo 32,768. Keep B178's measured-geometry P
prime `1099510054913` at the low projected switch. Round each
centered low input component to modulus `q'` before projection.
The new output at `q'` is under a separately sampled compact
weight-32 ternary secret. Price a Q'P row per residue secret
fragment, as in the B178 projection. For compact degree N' of
4,096 or 8,192, preserve the three disjoint residue classes at
coordinates `(N'/1024)j + g` for each source signal `16j+g`.
[B166 transport](166-projected-return.md) ·
[B178 modulus switch](178-module-sign-return.md)

After centered lifting at the *new* base, perform an optimistic
exact one-row forward switch to a dense compact evaluation
secret. Centering the low mask gives one digit before basis
extension. A row encrypting the sparse secret scaled by the new
auxiliary modulus supplies the high phase after centered
lowering. Use the fresh compact sparse phase's lift bound.
The old carry does not limit the new lift. Grant correctness
of the high switch for the screen. The new low target and all
cross-secret key relations would need a separate security review.

Apply canonical CoeffsToSlots to the raised compact phase,
evaluate the gain independently in both bit-reversed halves,
then gather and repeat the 256 gains at Q2, rescale to Q1, and
switch into the value ring of degree 16,384. Hold one Q limb
in reserve for the encrypted wide value product. This ordering
uses a smaller prefix for the gather. Both halves consume the
same gain function so the moved gather may pick the target
gain after the nonlinear stage. Do not substitute premature
addition of contaminated or overlapping lanes.

## Frozen gates

1. Compare exact nearest-round phases of B173's two actual F40
   words at the new prime. Use B180's rational sigmoid bands.
   Preserve separated bands of radius `9e-5`. The ordinary
   lifted scalar contract accepts all 33 integer translations of
   each residue under compact H32. Reuse the conditional Lean
   depth bound when the 66 points alternate about the midpoint.
   Check the sampling-independent low-switch bound in the B178
   accounting model with source error at most `2^-20` turns and
   low row errors of coefficient magnitude at most 20. Charge
   both modulus-switch and centered-lowering rounding. This is
   a specified sufficient model. An actual high switch and gain
   error remain open.
2. For scalar gain depth at least seven, give one distinct
   NTT-compatible Q prime per rescale, one nonoverlapping P
   basis prime, and one limb for the wide value product. Compute
   exact minimum QP floors with zero, one, two, and three CtS
   rescales, with and without the gather rescale. Compare against
   the representative dense ternary Category 128 limits 106 and
   214 bits at the two compact degrees. Give Q1 the wide NTT
   alignment when it changes the floor. These are public
   budgeting screens. The table supplies no concrete attack-cost
   estimate for the new sparse or related-key stages.
3. Enumerate the actual late gather maps on each half at both
   degrees. Include 1 replica as a free-replication lower screen
   and all needed replicas for the paid broadcast layout.
   Count BSGS occurrences and union of directly provisioned
   rotations at Q2. Separately retain the full dense canonical
   CtS contract on arbitrary compact lifted vectors. One required
   coefficient of the inverse real transform depends on all slot
   coordinates. If every effective rotation at the one-stage
   CtS is a sum of at most two directly keyed shifts (including
   identity), the unordered sum set of the union of the shifts
   must cover the whole slot group. For 4,096 slots this requires
   at least 90 nonidentity rotation offsets, even if baby and
   giant sets overlap. Prove the finite-cardinality implication
   in Lean. Count bytes with the most favorable one P, one row,
   one stored polynomial per key. Include a separate screen with
   the gather rescale granted for free. This conditional bound
   leaves additional composition of live rotations, structured
   sparse transforms and compressed key formats open. In
   particular, required physical occupancy and coefficient-uniform
   CtS differ from Zheng's repeated-slot setting.
4. Admit an encrypted pilot only if the declared exact and
   optimistic storage gates survive together. Persist failing
   rungs and all known omitted charges. Native CPU measurements
   and comparable security would be subsequent gates.

Use tracked B154/B166/B168/B173 receipts and exact standard
library arithmetic. The primary precedents are subring
encapsulation, functional bootstrapping, and sparse repeated-slot
transforms. SWIFT's public harmonic replicas change the
nonlinear representation and fall outside the single lifted
scalar model here. [Subring encapsulation](https://eprint.iacr.org/2025/1594) ·
[Functional bootstrapping](https://eprint.iacr.org/2024/1623) ·
[Zheng](https://opencryptology.org/2026/1023) ·
[SWIFT](https://opencryptology.org/2026/1163) ·
[Security tables](https://cic.iacr.org/p/1/4/26/pdf#page=12)
