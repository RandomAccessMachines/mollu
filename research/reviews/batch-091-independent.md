# Batch 091 independent review

## Cache semantics and exact controls

Let `r_u` and `r_v` be the fitted inverse roots for the previous and
current tokens. The past RoPE key already contains `r_u`. Its dot with
the raw current query gives `P`, so native attention gives `r_v P`.
The current query and key both contain `r_v`, so the native current
dot gives `r_v² T`. RoPE and the public query factor commute with the
real scalar. Replacing the current score's `r_v²` by a separately
fitted reciprocal is the only numerical intervention in the clear
score graph. The source uses `floor(h/2)` for four K/V heads shared
across eight query heads. [Specification](../batches/091-deferred-cache-normalization.md) · [Reference implementation](../../experiments/stories_deferred_cache_norm.py)

I recomputed the exact fixture's width-two dots from its raw inputs.
The past dots are `(4,8,13,22)` and the current dots `(10,16,11,31)`.
With `r=3/5` these give `(12/5,24/5,39/5,66/5)` and
`(18/5,144/25,99/25,279/25)`, matching all eight archived anchors.
Forward folding can read across a head at an unselected coordinate.
The anchor mask removes those coordinates before backward broadcast.
The first context head is `(-5/6,-1/3)` and the last `(3/5,28/5)`,
also matching the two-row fixture. [Exact fixture and archive](../../benchmarks/batch-091-deferred-cache-normalization.json)

The clear comparison uses the same fitted current K and V arrays for
all score arms. Its independent recomputation from raw projections
and later `r_v` scaling agrees within `1.78e-14` and `8.89e-16`.
This is sampled correspondence for a differently ordered binary64
calculation. It preserves the exact mathematical cache semantics.
The pinned Prune graph produces K and V from its attention RMS output,
composes RoPE into the K map, appends the resulting node IDs to the
per-layer cache, and passes them to later queries. It also has an
optional refresh at the RMS boundary. The paired consumer uses the
half-slot swap and masked head dot. Its later softmax is a distinct
encrypted implementation. The sibling code therefore supplies a
cache producer and consumer layout to compare, while depth six is
the modeled no-refresh Mollu producer under the stated schedule.
The clear replay retains four unique K/V heads. Prune's projection
repeats them across the 64 feature slots used by its query heads.
There is no archived encrypted cap or bit-identity result for this
specific proposed cache intervention. [Pinned Prune producer and head fold](https://github.com/RandomAccessMachines/prune-fhe/blob/61339db766a3d38ab1a64811e7a6b89466a10734/models/calibration/packed.go) · [Pinned paired consumer](https://github.com/RandomAccessMachines/prune-fhe/blob/61339db766a3d38ab1a64811e7a6b89466a10734/models/calibration/paired_attention.go)

## Fit and output contract

The archive covers 262,144 ordered pairs and 64 projected features.
Degree eight misses the gate at `(259,263,21)` with `5.06893e-4`
maximum error. Degree nine is the first qualifying tested degree,
at `1.63557e-4` maximum and `5.60227e-6` RMS error. The exact
delayed fitted control agrees with the native fitted output within
`5.11e-15`. The separate original-model score check reaches `2.66e-14`
and matches the archived B086 gate hash. These values describe the
clear attention and residual. The fitted native and degree-nine
residuals each leave the next RMS fit domain on 1,291 pairs, so that
existing successor contract already fails at the ordinary control.
[Finite result](../../benchmarks/batch-091-deferred-cache-normalization.json) · [Fit and domain protocol](../batches/091-deferred-cache-normalization.md)

The exact scalar degree argument is sound within its stated input
model. The fitted degree-ten polynomial has a nonzero leading term.
Squaring gives degree 20 and four parallel layers of binary products
with public affine operations can reach degree 16. The difference of
these polynomials has degree 20 and cannot vanish at the archive's
512 distinct exact energy points. This is a lower bound for an exact
single-energy scalar calculation. It leaves approximate reciprocals
and token- or cache-dependent inputs outside the bound.

## Level and key accounting

Let `m` be the rescale for the head mask, either zero or one. The
native current Q/K/V are ready at depth six. For cached K at depth
`c`, the native paired dot takes `max(c,6)+1+m`. The raw deferred
paired dot takes `max(c,1)+1+m`, followed by one product waiting for
both its result and the gain. At `c=6` the raw dot dominates even
with a gain vector available at depth five. With the mask in both
paths, the respective score depths are eight and nine. Without the
mask in either path, they are seven and eight. Computing the current
score separately at higher prefix leaves the delayed past-score
path and its extra multiplication on the critical path.

A score-only gain vector could put zero coefficients off anchors
and absorb the delayed head mask into its score product. This gives
an optimistic depth-eight tie against the existing masked native
path. The same gain vector must provide `r_v` over all current
K/V coordinates if it also serves the cache producer. Those
coordinates may overlap the self-score or zero-mask support. Fitting
one vector with shared powers alone leaves this placement unresolved.
An executable fused plan must identify disjoint support or charge
the extra evaluation, rotation, or masks. The eight-versus-nine
finding counts one head mask in each path. The matched
matched mask-free comparison still yields seven versus eight.

At equal cached cap the two plans use the same modeled forward and
backward head-rotation caps. In the high-prefix contrast with
`c=1`, the three backward rotations require `L−3` rather than
`L−8` if their other consumers stay below both. For `L=17` the
one-P singleton size `B(q)=(q+1)(q+2)/2` MiB gives 120 versus
55 MiB per such key. The forward rotations already have early
energy-reduction consumers in the model. Establishing the actual
union requires the half-row pairing, projection, and cache-write
consumers and the compatible material identity. This prediction
does not establish generated key bytes or live process memory.
[Arithmetic model and native key closure](../batches/091-deferred-cache-normalization.md#depth-and-key-decision)

## Disposition

Accept the restricted cache identity, the finite fit decision and
the depth comparison under its layout and fixed-prefix assumptions.
The unchanged-cache path supplies no depth advantage. A candidate
needs a demonstrated compatible K at depth four or earlier, or
another quantified change in the layout or dependency graph, plus
an ordinary FFN successor that admits the wider residual domain.
The proof, numerical receipt and modeled prefix geometry provide
no encrypted timing, security result, or novelty claim. This review
used source and receipt inspection and separate exact fixture
arithmetic during the reserved CPU window. The full ordered-pair
measurements come from the recorded replay. The B091 executable
source and parent B086 receipt SHA-256 values match those named in
the B091 archive.
[Replay command and environment](../batches/091-deferred-cache-normalization.md#reproduction)
