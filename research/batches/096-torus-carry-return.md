# Batch 096 torus carry at the CKKS return

Frozen on 2026-12-03 KST at `1dfb36a` after the initial carry
calculation and before the exact archive replay. The proposed
shortcut returns a Batch 089 extracted torus sample to the
established level-14 CKKS input of the affine continuation. Test
three explicit algorithms: public additive relabeling of torus
words into the destination modulus, centered componentwise lift
followed only by metadata changes, and ordinary real polynomial
decoding of the centered lifted phase. Also account for
proportional modulus switching and a bootstrapping bank emitted
directly in all destination limbs.
[Frozen lookup and continuation](089-two-token-logit-lookup.md) · [Archive](../../benchmarks/batch-089-two-token-lut.json)

The source modulus is `M = 2^64`. The ciphertext phase is
`b + Σ_i a_i s_i mod M` under a fixed binary source secret with
at least 64 active coefficients. Each input component uses its
representative in `[-M/2,M/2)`. Require correctness over the
arbitrary sample-mask space, including phases for the clipped
table intercepts `A = −1/2, +1/2`. The output codec uses
integer words at scale `2^16` and one torus step of `2^-17`
per integer word, so the normalized torus phase is `A/2`.
The required destination uses the archived first fifteen odd Q
limbs at level 14, real slot scale `2^34`, and the retained gap
multiplication from Batch 089.

**Frozen claims.** An additive map from the torus word group to
the destination residue group is zero. A centered lift can
preserve the individual words while changing the represented
intercept by two. Proportional modulus switching does preserve
the normalized phase up to rounding and transfers the intercept
at scale `Q/2`. An ordinary real polynomial of the centered
lifted phase with absolute real error strictly below `1/4`
in normalized phase units on all admitted inputs must have degree
at least 65. This excludes the phase-only decoder from a
level-20 to level-14 circuit in which each ciphertext
multiplication layer consumes at least one level. Allow the
lifted phase to arrive at level 20 without a level charge.

For the degree check, construct 66 valid input samples with exact
lifted phases `k ± 1/4` for `−16 ≤ k ≤ 16`. Record all
normalized phases, signed body and mask values, exact torus
reduction, and the number of alternating signs. Include a
separate wrapped witness at a near-zero decoded value. Verify
destination primes, levels, rounding, codec and modeled key
bytes against the archived lookup geometry in integer or
rational arithmetic.

The polynomial model starts from the scalar lifted phase and
public constants. Its accuracy is measured by real absolute
error. The circular torus metric would admit the lifted
phase itself. An exact distributional guarantee for masks
produced by blind rotation, secret-dependent preprocessing,
additional encrypted branch information, new modulus limbs,
bootstrapping, or alternative scale schedules requires
separate evidence. The ingress path remains a separate
conditional mechanism.

## Exact results

Write `Q = ∏_{i=0}^{14} Q_i`. Every additive map in the frozen
model is determined by the image of one. The order of that image
divides both `M` and the odd integer `Q`, so the image is zero.
For the centered lift choose `b = a_1 = M/2−1` on any active key
position and set the remaining mask entries to zero. The torus
phase is `−2` and the lifted centered phase modulo `Q` is
`M−2`. The discrepancy is one full turn, `2^17` integer table
words, or two units of the real intercept.

For proportional switching, write the unwrapped phase as
`b + Σ_i a_i s_i = φ + k M`. Apply `round(Q x/M)` to each
component `x`. The destination phase modulo `Q` is
`Q φ/M + ρ`, where `|ρ| ≤ (1 + ||s||₁)/2`. An intercept
`A` encodes as `φ/M = A/2`, giving scale `Q/2`.
For the archived level-14 product, `log₂(Q) ≈ 525.356196`.
The resulting scale has about 524.356 bits in base two, compared
with 34 for the required return. Further proportional drops
preserve the ratio between scale and modulus. A level-compatible
scale correction would need its own algorithm and error bound.

For each `k` and sign in the frozen roster set the body to
`±M/4`. Set `4|k|` active mask coefficients to
`sign(k) M/4` and the remaining coefficients to zero. These
centered components realize every ordered lifted phase
`k±1/4` and either encoded intercept. A polynomial within
strict error `1/4` has alternating nonzero signs at the 66
inputs. Continuity gives one distinct root in each of the 65
adjacent gaps. Multiplicative depth six permits degree at most
`2^6 = 64` from one encrypted scalar and public constants.
The archive verifies the mask and phase arithmetic and confirms
the six levels in the declared chain. The proof concerns
ordinary real decoding of a single lifted scalar with full mask
coverage. It leaves distributional accuracy on actual blinded
samples and other return representations open.

An ordinary expanded rank-one one-digit key writes two rows
with two ring components each for every short-secret coordinate.
At degree 8,192 and short dimension 820 this is 205 MiB per
64-bit limb. Directly instantiating that geometry in the
destination's fifteen Q limbs requires 3,075 MiB before adding
special primes, conversion keys, or gadget depth. The earlier
comparison leaves 365 MiB of gross raw CKKS-key savings and
160 MiB after the single torus bank. Both counts are geometry
calculations for the stated key representations.
[Exact witnesses](../../benchmarks/batch-096-torus-carry.json)

CHIMERA evaluates modular reduction and a Fourier slot
conversion in its TFHE-to-HEAAN route. PEGASUS replaces the
large switch bank by encrypting the short secret once and
evaluating partial decryption before modular reduction. Pinned
OpenFHE evaluates the carried phase using a Chebyshev
approximation with double-angle rounds. Its reverse coefficients
assume LWE dimension at most 2,048, below the direct extracted
dimension of 8,192. HERMES charges module packing at a base
modulus and HalfBTS to reach the large CKKS computation modulus.
These designs motivate pricing the carry and level recovery
together.
[CHIMERA §4](https://www.degruyterbrill.com/document/doi/10.1515/jmc-2019-0026/html) · [PEGASUS §IV](https://eprint.iacr.org/2020/1606.pdf#page=7) · [OpenFHE v1.4.2 evaluator](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/lib/scheme/ckksrns/ckksrns-schemeswitching.cpp#L1429-L1500) · [HERMES §5.1](https://eprint.iacr.org/2023/1244.pdf#page=25)

## Reproduction

The Python standard-library replay requires the unchanged Batch
089 archive. Its input and replay digests, exact Q product, all
66 signed samples, and rounding checks are serialized without
platform metadata. It recomputes the finite witness and raw
geometry. Backend latency, security, and a full encrypted
handoff remain open.

```sh
python3 -m experiments.stories_torus_carry \
  --b089 benchmarks/batch-089-two-token-lut.json \
  | diff - benchmarks/batch-096-torus-carry.json
```
