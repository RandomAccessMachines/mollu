# Batch 066 footprint of one-convolution FFN projection

Dated 2026-12-03 KST at source base `694c05d`. Replace the packed
input map of the pretrained Stories260K layer-zero gated FFN with
one public negacyclic polynomial product. The 32-query client still
encrypts only its input features. Both gate and up projections must
be available under encryption before activation, with all 64 final
coordinates still released as in E′. This screen considers the most
favorable affine boundary. It gives the proposed representation the
projection for free after reading the designated coefficients, so it
can reject a layout before accounting for a downstream conversion.
[Measured E′ comparator](061-real-ci-timing.md) · [Checkpoint capture](050-stories-ffn-feasibility.md)

## Exact geometry

Let $G=\mathbb Z/N\mathbb Z$. Encode each independent input
coordinate in one coefficient at $s_i+u_b$. Read the output for
row $j$, query $b$, from coefficient $t_j+u_b$. Here $u_b$
is a common shift for that query in the input and output. Sign
changes at wraparound, including known input and output signs, are
allowed. Permit a single polynomial coefficient to hold a pair of
weights for the gate and up branches. Price that pair as one ideal
coordinate even if a physical implementation requires more storage.
The product must compute both affine maps with no cross-query
contributions for all independent inputs. Coefficient selection is
the only input or output change besides monomial signs and shifts.

Let $S\subseteq G$ contain precisely the differences $t_j-s_i$
for nonzero required weight pairs. The claims tested are

1. Each sign class $\{w,-w\}$ of nonzero weight pairs requires an
   active difference. Different classes cannot use the same coefficient.
2. The translates $S+u_b$ are pairwise disjoint. Consequently
   $N\ge B\lvert S\rvert\ge B\,\#\{\text{sign classes}\}$.

For the first claim, a monomial input gives that output weight as the
selected product coefficient, up to sign. A zero weight cannot hide
a nonzero coefficient. For the second, suppose two independent
queries have $d+u_b=e+u_c$ with $d,e\in S$. Write $d=t_j-s_i$
for an active pair. At output $t_j+u_b$ and input $s_i+u_c$,
the difference is $d+u_b-u_c=e$. Its product coefficient is
nonzero, with either wrap sign, contradicting query isolation.
This proves the bound without estimates of rotations or noise.
The cleared algebra uses rational public weights represented by
their exact binary32 values. Over a finite ring the same argument
counts distinct sign classes of the represented weights in that ring.

The exact replay enumerates all shared-translation monomial layouts
for a two-query, two-input, two-output distinct-weight instance at
degree seven. It relaxes the signs on each edge in the impossibility
test, so failure excludes arbitrary monomial sign choices. At degree
eight it constructs the product attaining
the bound. The checkpoint replay reads the pinned weight bytes and
counts distinct nonzero pairs modulo a common sign. This also gives
the necessary ring dimension for the recorded 32-query workload.
Wire floors assume a degree-one RLWE with both physical components.
The tight bit floor further requires NTT primes $q\equiv1\pmod{2N}$.

## Quantized scope and alternative

Fix independent nearest-even dyadic weight scales in
`{4,8,16,32,64,128,256}`. Count the represented integer weight
pairs up to the same sign relation. At degree 16,384 the necessary
capacity is at most 512 classes. Score the 49 cells on the first
256 rows of the original Batch 050 capture with exact original
inputs, unmodified down weights and real SiLU. This isolates the
projection changes while giving the quantized arm exact activation.
Rank against the calibration reserves of 4% aggregate and 12%
worst-row relative error. Score only the best in-capacity arm and
the smallest qualifying-width arm on the separately released
256-row held-out split. Final gates are 5% and 15%. These are
finite numerical emulations. The scorer requires exact agreement
of selection, integer counts and digests and uses a `2e-10` absolute
regression tolerance for the reported relative errors. It grants
no uniform model-accuracy bound and admits no new encrypted profile.

This tests the single-product, shared-translation family. Tiled
products, coding a feature as a linear combination of coefficients,
and changing the number of encrypted query rows are different
circuits. Cheetah §3.2 uses the same coefficient inner product
for a single vector. Iron §4.1 gives a construction with the full
`queries × inputs × outputs` geometry and a tiled variant. Both
continue via an interactive sharing boundary. They do not remove
the conversion needed by the same noninteractive encrypted FFN.
[Cheetah §3.2](https://eprint.iacr.org/2022/207.pdf#page=6) · [Iron §4.1 and Theorem 4.1](https://proceedings.neurips.cc/paper_files/paper/2022/file/64e2449d74f84e5b1a5c96ba7b3d308e-Paper-Conference.pdf#page=5)

## Result

All 11,008 gate/up pairs in the frozen float32 checkpoint are
distinct modulo a common sign. The lower bound is 352,256 ideal
coefficient coordinates. The first power-of-two degree satisfying
it is 524,288, 32 times the measured E′ ring degree. Even one input
ciphertext limb at that candidate degree takes at least 8,388,608
bytes in native word arrays or 2,752,512 bytes with tight packing
and the NTT-prime floor. The measured native E′ request and reply
together occupy 2,097,884 bytes. These are coefficient and transport
observations, without comparing scheme security or claiming timing.
The favorable pair model charges no extra storage for its two values.
The toy rejects all 4,704 degree-seven layouts with distinct input
and output placements and gives a degree-eight witness.
[Exact receipt](../../benchmarks/batch-066-stories-ffn-convolution-footprint.json) · [Frozen Lean target](066-translation-packing-spec.md) · [Packing bound](../../Mollu/TranslationPacking.lean)

The quantized roster has 28 cells within the required class cap and
zero that pass the calibration reserves. The smallest class count
among reserve-passing cells is 1,562. Its required degree is at least
49,984 and the next dyadic degree is 65,536. Both locked cells were
evaluated on the same held-out rows. Indices and class counts retain
their exact replay, and the numerical evidence concerns only the
stated nearest-even weight scales with unmodified W2 and true SiLU.

| Control | Gate/up scales | Classes | Calibration aggregate / worst | Held-out aggregate / worst |
| --- | ---: | ---: | ---: | ---: |
| Lowest risk within capacity | 32 / 32 | 332 | 7.448% / 29.982% | 7.489% / 29.539% |
| Fewest classes among reserve passes | 128 / 64 | 1,562 | 3.317% / 10.618% | 3.429% / 12.287% |

As a separate robustness check, the independent review allows the two
weight coordinates to flip sign separately. All 11,008 exact pairs
are still distinct. The broader quantized class relation admits
34 cells at the baseline degree and none passes calibration.
[Independent review](../reviews/batch-066-independent.md)

Reject the one-product 32-query affine replacement under the shared
translation contract. A separate control at one query can use two
real output polynomials for the gate and up arms at degree 16,384.
The coefficients from a Cheetah-style product are then spaced 64
apart. After a common monomial shift, apply six parity projections
to keep precisely the multiples of 64. On level-$k$ input exponents
divisible by $2^{k-1}$, the automorphism $X\mapsto X^{1+2N/2^k}$
multiplies the monomial indexed by $i$ by $(-1)^{i/2^{k-1}}$.
Adding and halving removes the odd exponents in that quotient.
Each fold pays a full-ring automorphism and its key switch. Any
follow-up must charge the output representation and possible split
activation for 172 values. A different construction can place the
output embedding directly into public weight columns, with a full-ring
trace preserving the selected subring. Compare its complete online
work against a tuned one-query repeated-input CKKS control.
A small plaintext subring following projection does not authorize
a smaller secret or ring.
[Next experiment and orbit requirements](../continuation.md)

## Reproduction

Use Python 3.12.10 and the pinned NumPy requirements. Regenerate
the two captures using their original instructions if the local
artifacts are absent. The exact-only mode needs only the original
capture and performs no numerical fitting or scoring. The
checkpoint manifest and raw weights are checked before counting.
If a new capture writes different platform metadata, restore the
frozen JSON from `capture` in the Batch 050 screen receipt and
`new_capture` in the Batch 054 transfer receipt. Serialize with
sorted keys, two-space indentation and a trailing newline, using
the same binary tensors beside the restored manifests.
[Original capture](../decisions/batch-050.md#reproduction-and-decision) · [Held-out capture](../decisions/batch-054.md#replay)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m experiments.stories_ffn_convolution_footprint self-test
python3 -m experiments.stories_ffn_convolution_footprint exact \
  .check/b050/stories260k-ffn-trace.json \
  --check benchmarks/batch-066-stories-ffn-convolution-footprint.json
python3 -m experiments.stories_ffn_convolution_footprint replay \
  .check/b050/stories260k-ffn-trace.json \
  .check/b054/fresh/stories260k-ffn-trace.json \
  --check benchmarks/batch-066-stories-ffn-convolution-footprint.json
```
