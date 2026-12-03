# Batch 229 · Sharing the selector leaves independent-address coefficient work unchanged

One realized RGSW bank can serve independently addressed strands with
the same secret. Bundling those strands into a wider ring leaves the
modeled external-product coefficient visits unchanged. Using a CRT
lane interpretation to fuse the lane products also changes the
existing lift and lowering semantics. Close degree-scaled packing as
an arithmetic improvement for this producer. Retain the exact
same-bank strand identity for future implementations that target
key traffic or introduce a different address producer. [Frozen scope](229-packed-selector-spec.md) ·
[Exact receipt](../../benchmarks/batch-229-packed-selector.json)

## A compatible bank can be reused across coefficient strands

Write `Y=X^b` and `C(X)=sum_j X^j C_j(Y)` in the degree-`bn`
negacyclic ring. An embedded secret `s(X^b)` has the same support
size and acts on every strand by multiplication with `s(Y)`.
Embedding a realized small key column as `K(X^b)` gives

```text
[C(X) K(X^b)]_j = C_j(Y) K(Y).
```

The insertion of zeros and selection of coefficients commute with
coefficientwise digit lifts, centered representative selection and
lowering. The exact realized errors therefore agree strand by strand
with serial applying the same key column. This includes nonzero key
errors and is stronger than equal noiseless gadget messages.
Independent rotations `C_j -> Y^d_j C_j` remain public per-strand
operations. They can use independent body and mask words without
reissuing a key. The joint key transcript still includes the signed
indicators under the same secret. [Existing B227 four-strand native control](227-native-direct-carry.md)

## CRT multiplication and basis conversion give different answers

At a fixed prime with the necessary roots, the wider ring splits
into a product of `b` smaller algebras. Relative to the embedded
`Y`, projections send `X` to roots of `alpha^b=Y` in the
smaller ring. The small key projects identically into every lane.
CRT can encode distinct public monomial multipliers, and ring
multiplication preserves lane products at each individual prime.

The basis-changing external product also needs the same digit in
its auxiliary limb and the same centered lowering correction.
At degree four, take `Y=X²`, small ring `Y²+1`, q=17, P=41 and
the same secret `s(Y)=Y`. The positive lane sends `X` to
`3(1+Y)` modulo q and `12(1+Y)` modulo P. Both images square to
Y. The native unsigned digit lift of the wide Q polynomial `X`
projects to `12(1+Y)` at P. Projecting at q first and then lifting
the resulting coefficients gives `3(1+Y)` at P. The two valid
maps give different QP limbs.

For the centered lowering witness let the Q polynomial be zero and
the P polynomial be `X`. Projecting the wide lowered result gives
`2(1+Y)` modulo 17. Projecting the two limbs first and then doing
the same native centered lowering gives `8(1+Y)` modulo 17.
The discrepancy holds with the identical subring secret. This
refutes a general intertwining rule and leaves open specially
aligned input families or a different packed decomposition. A
wrapper that explicitly decodes the lanes before the basis changes
can preserve the old semantics and must charge those operations.

The executable oracle verifies 64 fixed-prime multiplication-basis
cases, distinct positive and negative public shifts, two selector
bits and two independently populated strands with one shared bank.
On the bit-one update the two observed local error polynomials are
`(16,0)` and `(0,1)` modulo 17. The full evaluated ciphertexts and
their error terms agree with separate executions. The example also
reproduces both failing CRT basis-change diagrams. In the reviewer's
reachable complete-switch counterexample, CRT-join the two bit-one
shift differences as q-polynomials `(1,15,14,2)` and
`(14,13,9,12)`. The wide native-style external product projects
to phases `(0,16)` and `(16,10)`. Separate application of the exact
same key gives `(6,14)` and `(11,9)`. Thus the two basis differences
need not cancel in a full external product. [Exact oracle](../../experiments/packed_selector_lanes.py)

## Fixed workload and generous work forecast

B168 supplies 256 protected addresses, from 32 queries and eight
heads. B220 spends 687 binary updates on 32 degree-512 strands per
gain. A B227 direct carry pays two indicators at each of 512 mask
coordinates across four strands. Grant exactly one carry per
address even though different field and chart phases can require
more. Count all public digits at the scope of the existing schedule.
The two measured B220 donor lanes used every coordinate at this
schedule. Applying the same public zero-digit omission in both
arms would give a separate, data-dependent count.

| Modeled work | Gain rotor | Direct carry rotor |
| --- | ---: | ---: |
| External products at degree 512 | 5,627,904 | 1,048,576 |
| Wide calls at native-prime root limit | 87,936 | 8,192 |
| Degree-coefficient visits, either grouping | 2,881,486,848 | 536,870,912 |

Every direct wider product handles `b` independent dense strands,
uses degree `b·512`, and reduces the call count by at most `b`.
This leaves **3,418,357,760** degree-coefficient visits before
transforms. The B220 transform count is 12 per product. For each of
two input components count inverse transforms at q and P and a
forward transform at R. For each of two output components count an
inverse transform at R and forward transforms at q and P. The
one-prime RGSW count is 10 per product. Each of two input components
uses an inverse q transform and forward q and P transforms, while
each of two outputs uses an inverse P transform and a forward q
transform. Multiplying those counts by degree gives **39,946,551,296**
transformed prime-coefficient visits. The model measures neither
butterflies nor memory traffic and excludes gadget pointwise
products, monomial routing, reading keys, packed output transport,
Trace, extra corrections and all weighted tensors. [B220 switch source](../../experiments/quantized/stories_protected_carrier_test.go) ·
[Pinned RGSW evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rgsw/evaluator.go)

The actual q, P and donor auxiliary admit negacyclic degrees up to
131,072, 65,536 and 32,768, respectively. Relative CRT splitting
needs roots for the wide order at every active prime. Packing
corresponding physical strands can at most bundle 64 gain addresses
or 128 carry addresses in one CRT group. Bundling entire logical
states reduces these maxima to 2 and 32. The wide-call table grants
maximal physical bundles and ignores the basis-change obstruction.
Coefficient-interleaved custom module kernels can retain the
small-degree transforms without assuming wide roots.

The already shared small-bank B220/B227 pilot serialized to
**71,738,256 B**. Pure bundling yields no additional count of
reusable keys. A dense native degree-scaled selector bank would
instead allocate 2,161,115,136 B of gain key coefficients and
4,294,967,296 B of carry key coefficients at those maximal physical
widths, before headers, other keys or runtime scratch. These are
geometry estimates. The B168 full projection uses **64,493,158 B**
of measured serialized keys, 16 ciphertext products and 15 rescales,
with a 206.968 ms diagnostic CPU median. Its cryptographic operations
and boundary differ from this selector-only estimate. Neither a
speed ranking nor security equivalence follows. [Paid B168 reference](168-shared-weighted.md) ·
[Observed B227 pilot inventory](227-native-direct-carry.md)

## Decision and reproduction

A smaller number of degree-wide operation invocations does not
resolve the direct coefficient-work obstacle. Test an amortized
producer only at an interface that changes the encrypted address
organization before per-head extraction. A concrete gate is to
derive sparse RLWE-to-MLWE extraction for the existing protected
F40 coefficient roster, then price support-encoded updates, odd-field
return and any required repacking. Li et al. combine sparse extraction
with encrypted polynomial multiplication and transformed automorphism
reuse. Bergerat et al. share an actual common mask and change the
secret-column representation. Both supply relevant baselines for a
different producer. Neither is instantiated by wide CRT bundling
of the already extracted independent addresses. [BatchBoot, §4.2 and Algorithm 3](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf) ·
[Sharing the Mask, §1.2 and Appendix B.3](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf)

The direct CRT precedent is Li et al.'s composite NTT, which joins
distinct lane-specific `P_kQ_k` moduli at fixed degree after per-lane
digit decomposition and splits them before rounding. It uses
lane-specific blind-rotation keys and a composite-word kernel. The
fixed-basis degree expansion and shared-key claim screened here
leave that construction open as a comparison. [Faster Bootstrapping via Modulus Raising and Composite NTT, §4.3 and Algorithm 5](https://d-nb.info/1312413913/34#page=17)

The exact Python replay ran locally on macOS ARM64 with CPython
3.12.12. No encrypted execution, benchmark or Lean change was made.
The receipt binds its three existing experiment inputs by SHA-256.

```sh
python3.12 -B -m experiments.packed_selector_lanes --verify
```
