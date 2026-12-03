# Batch 091 deferred query normalization with a live KV cache

Frozen on 2026-12-03 KST at `20a5af9` before fitting the reciprocal
or evaluating any error from the proposed schedule. Use the pinned
Stories260K first layer and all 512² ordered token pairs at position
one. Hold a normally scaled, already RoPE-transformed position-zero K
and its matching V fixed across arms. The input is an ordinary new
embedding ciphertext and a compatible encrypted cache. Token selection
and its handoff are outside this cut. Keep both current K/V writes,
including rotation at position one for K, in the same representation.
The existing two-row cached attention is the operational control for
layout and scoring. It has no public per-token score correction.
[Pinned model](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c) · [Prune paired attention](https://github.com/RandomAccessMachines/prune-fhe/blob/61339db766a3d38ab1a64811e7a6b89466a10734/models/calibration/paired_attention.go) · [Batch 086 roster](086-two-private-token-rank.md)

Let `E(v) = mean(x_v²) + 1e-5`. Use the existing degree-ten
Chebyshev inverse root `r(E)` on `[0.03,0.16]`. Fold gamma, position-one
RoPE and the public `1/sqrt(8)` score factor into the appropriate
maps. In each real width-eight query head let `P` be the raw query
dot the normalized cached key and let `T` be the raw query dot the
raw current key. GQA uses the actual index `floor(h/2)`, with four
key/value heads shared by eight query heads. The native
control normalizes current Q/K/V and scores both positions. The
exact delayed control places the factors `r` and `r²` after the
two dots. For the candidate fit `h_d(E)` to `1/E` by interpolation at
`d+1` Chebyshev nodes on the same frozen interval, for each degree
1 through 10. The candidate gap is `r P − h_d T`. Do not retrain
weights, change the existing inverse root, use token-indexed
corrections or optimize the interpolation against the pair roster.
[RMSNorm](https://arxiv.org/abs/1910.07467) · [RoPE](https://arxiv.org/abs/2104.09864) · [Commuted affine model](083-commuting-rms-affine.md)

Use the same stable real sigmoid of the gap in all arms. Combine the
two actual normalized values and apply the actual `W_O` and current
residual. Require at most `5e-4` maximum absolute difference over all
64 output features and all 262,144 pairs against the native fitted
control. Record RMS, worst coordinate, the scalar and gap changes,
and relative L2 error against the original model with exact inverse
roots for both tokens. Select the smallest qualifying degree. Require
finite values, the fixed energy domain, and agreement of the exact
delayed control and an independently reconstructed B086 original
score roster within `5e-12`. Verify K/V writes agree exactly across
the delayed and native fitted paths. Report the next RMS energy
range against the fixed FFN fit domain. The real finite gate through
`W_O` is a screen for the intervention. The encrypted sigmoid, actual
slot-scale and error alignment, downstream FFN, and a uniform CKKS
error bound have separate obligations.

Use a matched N=32768 arithmetic model with common public raw-map
preparation and the same paired two-position dot. Charge a shared
normalization product when the baseline packs Q/K/V. Count separate
delayed K/V scaling, score corrections, and an explicit scalar
dispatch when `r` and `h_d` are computed separately. Show whether a
Chebyshev polynomial-vector plan can share powers and remove that
dispatch, accounting for its public coefficient vectors. Include
dot head reduction/broadcast, scalar placement, half-row pairing and
output projection. Report levels relative to the input rather than
assuming a new ring or parameter chain. Separate mandatory key
identities from prefix forecasts, and compare independent and fused
lane plans only where their layout work is identified. A one-level
dependency improvement with higher arithmetic or memory does not
establish speed or a smaller realized bank. Take an encrypted next
step only for a degree passing the finite gate and a specific
layout that can deliver the modeled depth gain with the same output
and cache contracts. Credit ordinary CKKS vector evaluation and
existing encrypted normalization methods.
[Pinned vector evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial.go) · [THOR](https://eprint.iacr.org/2024/1881)

The initial draft wrote `floor(h/4)` in prose. It was corrected
against the pinned checkpoint header before reading replay results.
The intended scope and the executable mapping both use the actual
checkpoint's eight query heads and four K/V heads.

## Outcome

Degree nine is the smallest tested reciprocal that passes the
`5e-4` attention gate. All 262,144 ordered pairs and all 64 output
features were checked. Degree eight misses at `(259,263,21)` in
zero-based previous-token, current-token, feature order. The exact
delayed control differs from native fitted attention by at most
`5.11e-15` after `W_O`. The independent real-sine/cosine reconstruction
agrees with the original Batch 086 gaps at `2.66e-14` and reproduces
its archived gate hash.
[Finite observations](../../benchmarks/batch-091-deferred-cache-normalization.json) · [Executable reference](../../experiments/stories_deferred_cache_norm.py)

| Arm | Maximum displacement from fitted control | RMS displacement | Aggregate relative L2 against original |
| --- | ---: | ---: | ---: |
| Native fitted normalization | 0 | 0 | `4.30610e-6` |
| Exact delayed fitted root squared | `5.10703e-15` | `1.75695e-16` | `4.30610e-6` |
| Direct degree-eight reciprocal | `5.06893e-4` | `1.32697e-5` | `3.60613e-5` |
| Direct degree-nine reciprocal | `1.63557e-4` | `5.60227e-6` | `1.61896e-5` |
| Direct degree-ten reciprocal | `4.40204e-5` | `1.52179e-6` | `7.03482e-6` |

The score alternatives share the fitted rotated K and V writes.
An independent computation forms these writes by scaling the raw
maps afterwards. It agrees with the native write to `1.78e-14` for K
and `8.89e-16` for V. The fitted writes differ from the original-model
K and V by `3.78e-4` and `2.45e-5`, respectively. Each write retains
four width-eight heads with the same query-head replication as the
native consumer. The packed score fold was checked with exact
rationals. The clear projected context plus current embedding returns
the ordinary 64-feature residual. The existing successor fit interval
`[0.06,0.22]` fails independently of the score rearrangement. Both
the fitted control and degree-nine run have 1,290 pairs below the
interval and one above it. The native range is about
`[0.0449271,0.232865]`. This rejects using the earlier FFN domain
unchanged for the whole roster.

## Depth and key decision

Let depth count dropped Q primes from the common starting level `L`,
and let `c` be the cached K's depth at read time. The raw affine maps
are ready at depth one and the current inverse root at five. In the
ordinary path the normalized current Q/K/V are ready at six. The
native masked score is therefore ready at `max(6,c)+2`, counting
one packed dot multiplication and one anchor-mask rescale. The
deferred masked dot is ready at `max(1,c)+2`. Even with a shared
degree-ten polynomial vector delivering both fitted gains at depth
five, the corrected score is ready at `max(5,max(1,c)+2)+1`.

| Cached K depth | Native masked scores | Honest delayed with separate gain masks | Degree-nine delayed with polynomial vector |
| ---: | ---: | ---: | ---: |
| 3 or less | 8 | 8 | 6 |
| 4 | 8 | 8 | 7 |
| 5 | 8 | 8 | 8 |
| 6 | 8 | 9 | 9 |

On the fixed-chain no-refresh path the previous K was written at
depth six, including in the commuted affine ordering. An ordinary
fixed-Q product aligns the operands to the lesser active prefix.
The deferred dot therefore loses one level overall. Reordering the
head mask around its correction still consumes both levels. A
matched mask-free accounting also loses one level, with native
depth seven and deferred depth eight. Close the unchanged-cache
proposal. A high-prefix cache would be a distinct design with a
charged production or refresh path.

An honest separate scalar `r(E)²` has degree 20 because the fitted
root has nonzero degree-ten term. Four layers of binary multiplication
and public affine operations in the single energy variable produce
degree at most 16. The 512 embedding energies are distinct under
exact rational arithmetic on their dyadic input words. Equality
with the degree-20 polynomial at all these points would contradict
the root bound on a nonzero polynomial of degree at most 20.
This rules out exact depth-four scalar production in that model.
It leaves algorithms that use other inputs, approximate, or change
the cache representation outside the conclusion.

The packed accounting gives the control two ciphertext products
for joint current normalization and the paired dot. The delayed
correction adds a third product and exact squared-root gain adds a
fourth. Both complete the same value weighting and output projection.
A separate reciprocal incurs another polynomial evaluation pass and
two plaintext lane masks for packed gains. The possible vector path
pads both polynomials to degree ten, shares powers, and uses per-slot
coefficient encodings. It needs `r` on the past-score half and any
packed current K/V support, and reciprocal on the self-score half.
Dispatch, coefficient temporaries and any cache-row extraction need
their own implementation accounting. The ordinary zero-padded Q/K/V
and `W_O` maps each have 127 nonzero diagonals. Cyclic 64-diagonal
versions require the matching repeated operand at each boundary.
The shared score layout requires the half-slot rotation, forward and
backward head folds and the public anchor mask.

At the actual unchanged cache depth both arms require the same head
rotation prefixes. In the high-prefix case with `c=1`, the three
backward head rotations move from cap `L−8` to `L−3` if no other
consumer already dominates. At `L=17` this alone changes each
head-only singleton one-P key from 55 to 120 MiB in coefficient
payload. This is a conditional cap calculation. The +1/+2/+4
forward keys already have early energy-sum consumers. Whole-bank
effects depend on all half-row, cache, projection and suffix uses.
Runtime, cryptographic security, encrypted precision and realized
memory remain unmeasured. The finite result shows when the scalar
approximation is numerically useful and why an ordinary low-prefix
cache prevents the proposed depth saving.

The next discriminating check is to look for a genuinely usable K
produced at cap `L−4` or higher by an existing decode plan. Include
the upstream cost and the same persistent cache write. Until such a
witness exists, retain native scheduling and avoid an encrypted
trial based on an artificially high-prefix cache.

## Reproduction

The replay used Darwin ARM64, Python 3.12.10 and NumPy 2.3.5 with
the three BLAS/OpenMP limits set to one. The receipt records its
source and checkpoint digests and the parent B086 receipt digest.

```sh
mkdir -p .check/b091
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_deferred_cache_norm \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  > .check/b091/deferred-cache-normalization.json
cmp .check/b091/deferred-cache-normalization.json benchmarks/batch-091-deferred-cache-normalization.json
```
