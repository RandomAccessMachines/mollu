# Batch 174 · Paired attention through the first transformer block

Frozen at `9d5ab731` before the public reference and encrypted pilot.
Carry B171's projected two-token inputs through the same attention,
skip and fitted RMS, then the Stories260K first SwiGLU, W2, and
encrypted residual add. Use the B132/B154/B170 32-pair roster and
its disjoint warmup. The first layer begins at the already projected
Q/K/V and encrypted skip boundary and returns its real model feature
vector. Projection from tokens, later layers, and release remain
different workloads.

## Paired layout

Use N=32,768 and the B171 lane order periodically repeated twice in
16,384 physical slots. The logical index is `q + 32h + 256f`. At
the RMS output only h=0 carries paired features `x_f + i x_(f+32)`.
Fold with positive rotations 32, 64 and 128. When guard values are
zero, the replicated value reads feature f at h=0 and feature
`f+1 mod 32` at every h>0. Include that carry in the public column
indices. Do not refresh or decrypt this interface in the reserved
depth arm. Record realized guard and projection errors.

Assign hidden row j to `h = j mod 8, f = j / 8`. For each of the
32 cyclic feature diagonals apply the two complex-linear maps on
z and its conjugate, using coefficients `(a-i b)/2` and `(a+i b)/2`
where a and b represent `W1/5.5 + i W3/64` for the corresponding
feature pair. This produces `gate/5.5 + i up/64` and reuses the
same factorization across both starts. The linear maps and rotations
follow the existing SIMD diagonal method. The two-plane
composition follows ordinary complex-real splitting.
[SIMD matrix arithmetic](https://eprint.iacr.org/2018/1041) ·
[Established FFN gate](092-real-projected-commuted.md)

Use the fixed B092 radius-5.5 degree-eight SiLU fit and step 1/64
with the existing blocked four-level complex-step evaluator. With
the input at Q6, projected hidden slots are at Q5, the primitive at
Q1 and normalized output at Q0, all using the same six-prime budget.
Take `Im/step` at Q1 and apply the single paired-real W2 map with
coefficient `W2[f,j]+i W2[f+32,j]` to each hidden subgroup h. The
three positive head folds reduce subgroup partials at h=0. Add
the actual encrypted pre-MLP residual at h=0. Check finite values
throughout and active features in both replicas. Nonzero h output
slots are unspecified and would require charging any masking or
switching cost at subsequent consumers.

## Frozen gates and experiment

Insert archive Q[6:12] below the exact consumed B171 primes but
above its Q0. Composed starts at Q20. Shared starts at Q19 with the
same output level and scale at every downstream boundary. Publish
exact keys at each arm's actual maximum consumer cap, reusing common
material where caps agree. Reuse the same actual encrypted skip in
the two starts. Model single-arm deployed bytes and measure each
serialized bank. The comparison is sampled numerical and diagnostic
CPU evidence. Exact log2(QP) is reported separately from any
joint-transcript or concrete security determination.

Keep all B171 error gates at shifted levels. Require `5e-4` complex
absolute error for the affine gate argument and `2e-3` for the
encrypted layer against the fixed fitted computation. Against the
original checkpoint require B092's 5% aggregate and 15% worst-row
relative gates both on the FFN residual contribution and on the full
layer result. Compare to the true residual separately so an accurate
skip cannot hide a poor MLP. Record max absolute original-model error
and domain checks `|gate/5.5| <= 1`, `|up| <= 8` for all valid hidden
coordinates in the reference. Require the 2,048 occupied complex
slots of the two replica outputs at Q0 and scale `2^34`.

Start with a full-ring pilot and preserve any failure. If it passes,
use four fresh paired key blocks in AB/BA/AB/BA order and one disjoint
warmup per arm in a coordinated exclusive local reservation. Retain
`GOMAXPROCS=2` and `GOGC=100` with `GOMEMLIMIT=4000MiB` to account for
N=32,768 and the wider banks. Record paired CPU, serialized bytes by cap and
allocation volume. Label the campaign diagnostic without a bound
observer. Require an improvement in every key block and a median
paired CPU ratio at most 0.95 for a practical speed win.

## Frozen theorem scope

For `h<heads` the unique i in `[0,heads)` with `(h+i) mod heads=0`
is `(heads-h) mod heads`. When heads and feature period are positive,
that representative reads feature `(f + [h≠0]) mod features` after
cyclic rotation. For any complex a,b,z and real x,y with z=x+i y,
the two linear planes combine to `a*x + b*y`. These are exact slot
and index statements. Encoding, error propagation, and key switching
have separate executable gates.
