# Batch 131 · Project two lookup lanes during key switch

Frozen 2026-12-03 KST from `44a6a1b` before implementation.
The B130 layout needs sixteen independently prepared value
blocks because its full raised orbit has stride four.
Keep the actual phase in two source coefficient classes
while switching to the same degree-8,192 target. Place the
classes at offsets 0 and 64 modulo 128. This would permit all
64 projected features in one encrypted value contraction per
tile and field. It leaves the modulus-switched inherited
phase and the independent field carriers unchanged.

## Phase and indexing contracts

Write the already switched source-modulus phase `b+a*s`
in `Z_q[X]/(X^2048+1)`. For `Y=X^32`, write each polynomial
as 32 grades `Σ_r X^r a_r(Y)` of degree below 64. Embed
`Y` as `Z^128` in the degree-8,192 target. Define the linear
projection `J(f)=ι(f_0)+Z^64·ι(f_1)`. For each source secret
grade `s_r`, the public mask is `J(a X^r)` and the row
encrypts `P·ι(s_r)` under the independent target secret.
Grade `k∈{0,1}` of that mask uses index `(k-r) mod 32` and
has one `Y` carry exactly when `r>k`. The last `Y` shift
uses the negacyclic sign. Accumulate all 32 row products
in `qP`, lower once, and add `J(b)`.

At the ideal interface the resulting phase is `J(b+a*s)`.
This contraction avoids a trace multiplier on inherited
selected-lane error. It adds fresh switch and ModDown
error. The added error can be dense. A right value gadget
for feature `f=0…63` uses coefficients at exponents `f`
and `f−64` with the native negacyclic sign. Both channels
contribute to output coefficient `f`, while other terms of
the inherited stride-64 phase cannot reach it. Switch
noise outside stride 64 can still reach every feature.

Freeze the following Lean targets in `Mollu.LaneProjection`.

- `projected_phase` for an `R`-linear map from an `R`-algebra
  to an `R`-module, proving that projecting the phase under
  a secret expressed as a finite sum of basis terms gives
  the corresponding sum of scaled projected masks.
- `unique_grade_index` for representatives `i,r,k<d`,
  proving that `(i+r) mod d = k` identifies index `k−r`
  when `r≤k` and `d+k−r` otherwise. The associated carry
  is zero or exactly one block of size `d`.
- `no_feature_alias` for integer nonnegative indices
  `i,j<m` and payload lanes `f,g<F`, with `F,m>0`.
  If `(i−j)*F+g−f = F*m*w`, prove `i=j`, `g=f`, and `w=0`.

The proof statements concern algebra and support. They do
not identify a plaintext polynomial with an NTT layout,
assert exact native key switching, or establish security.

## Execution and decision

Evaluate the same B130 shifted right operands in one
64-feature block per field, preserving target `q,P`, public
projection and all decoded output gates. The dense key rows
can use the degree-128 embedded mask NTT and its replicated
ordering inside the degree-8,192 transform. Check that
embedding against a full target transform. Conversion from
the torus and from q to the auxiliary prime must keep their
rounding conventions explicit. Publish each source grade
row only under the larger independent target ring secret.
There is no small-degree encryption secret here.

Compare the same separate `11×3` and bundled `9×5` profiles
on the B130 roster and key-block schedule. Use the same
realized short input and prepared operands within each pair.
Record exact lookup, head and final residues, and the
full centered CRT output. Count reusable switch keys and
request gadgets separate from the blind-rotation bank.
The predicted 16-fold per-query product reduction is from
1,024 to 64. The new costs are 32 row contractions per
projected tile and one common lowering. Report online,
preparation and any wire/deployment differences separately.
Compare complete profile measurements with B130 and B110
at the declared boundaries. Preserve accuracy misses and
phase margins. A B110 comparison still needs a matched
query-packing and joint-security argument.

HERMES already gives twisted coefficient extraction to
MLWE and hoisted column packing from MLWE to RLWE. This
candidate specializes those operations to the two selected
lookup grades and fuses the application-specific target
interleave with the switch. It does not claim novel generic
projection or scheme switching.
[HERMES §4.2–4.3](https://eprint.iacr.org/2023/1244.pdf#page=16) · [Field switching](https://sites.cc.gatech.edu/fac/cpeikert/pubs/ring-switching.pdf) · [Unprojected full control](130-four-field-full-value.md)

## Outcome

Both modes pass all eight paired packets. Each matches
1,024 selected lookup words, 16,384 weighted-head words,
2,048 final field words and 512 centered reconstructed
features. The largest sampled real feature error is
`3.283553e-4`. Each field phase agrees exactly with its
projected carrier scalar. The largest retained and discarded
raw residuals are 4,189 and 4,758 modulus-q words across
both modes. The B130 and B131 runs use new keys and masks.
This result qualifies the sampled projected bundle. It
cannot determine what the projection would do to the same
B130 blind-rotation phase that missed its accuracy gate.

The archived phase replay computes the output with only the
realized inherited coefficients and actual encrypted mean.
The bundled error peaks at 0.42882450 field cells from that
part. Selected-coordinate switching adds up to 0.00150297
cells. The remaining dense-coordinate and external-product
error reaches 0.01024218 cells cumulatively. The largest
actual final error is 0.43461233 cells. These are separate
sampled maxima with different witnesses. The receipt
combines dense switch and RGSW errors in the remainder.

| Quantity per query | Separate `11×3` | Bundled `9×5` |
| --- | ---: | ---: |
| Median online CPU, ms | 1,922.761 | 1,484.999 |
| Median lookup CPU, ms | 1,773.857 | 1,384.369 |
| Median projected-switch CPU, ms | 102.444 | 51.469 |
| Median fold CPU, ms | 47.142 | 48.074 |
| Serialized reusable key bytes | 132,254,760 | 214,830,120 |
| Prepared bytes | 34,132,728 | 34,132,728 |
| Output bytes | 525,560 | 525,560 |
| External products | 64 | 64 |

The paired online CPU ratio is 0.772153, with range
0.766839–0.774495, and preparation has shared median CPU
66.037 ms. Prepared traffic is 15.98× smaller than B130's
16-block interface. The 32-row bank adds 8,129,440 bytes
over the old single-row switch. Each row holds the same
native degree-8,192 payload shape. The sparse transform
processes public mask coefficients with a dense target
secret. Both profiles keep the trusted request-dependent
issuer. The strongest [terminal CKKS result](132-terminal-packed-ckks.md)
is faster and uses less prepared wire and key material.
[Raw](../../benchmarks/batch-131-lane-projected-value-raw.json) · [Exact replay](../../benchmarks/batch-131-lane-projected-value-replay.json)
