# Batch 193 · A depth-five weighted projection misses the accuracy gate

Reject independent odd gains of degree at most 31 for the existing F40-gap and F13-value projection. An exact rational certificate gives a worst-component error of at least **0.0005462730837491092** over the selected public equations, above the **0.0005** gate. Each of the eight heads could choose its own unrestricted real coefficients. Keep the shared P47 terminal control and the composed first-block control. The paired-complex dot control has the same three automorphisms and the same terminal key bytes, so it also stops before native testing. [Frozen specification](193-weighted-depth-five-spec.md) · [Exact receipt](../../benchmarks/batch-193-weighted-depth-five.json)

## Fixed workload and modeled savings

The usual encrypted Stories260K packet has 32 ordered token pairs and 64 features per pair, for 2,048 components. Its separate warmup contributes 64, giving 2,112. B193 makes a different public offline corpus for the mathematical test. After the frozen roster exclusions and domain filter, 4,095 ordered pairs supplied 262,080 candidate scalar components. The prescribed residual ranking and head-extreme samples selected 2,144 distinct pair-feature equations. Of these, 129 carry nonzero dual weights and 128 provide inverse witnesses. The 128 reserved pairs were unnecessary after the rejection. The executable verifies the archived B132 warmup F40 gaps, F13 values, and model reference before producing new equations. [Public fixture](../../benchmarks/batch-132-terminal-packed-attention-fixture.json) · [Screen and replay source](../../experiments/stories_b193_weighted_depth_five.py)

For head \(h\), write the output contribution as the known mean plus \(D_h p_h(x_h)\). The schedule splits each \(p_h\) at T16, T8 and T4, sharing four even Chebyshev powers and both weighted baby powers. It uses \(D_hT_3=(2T_2-1)D_hT_1\), seven merges, and one common dot product, for 14 modeled ciphertext products versus B168's 16. In exact arithmetic, if the circuit starts with the independent gap and value variables and preserves this separable odd form, any five multiplicative rounds limit its total degree to 32. The gain accompanying one value difference then has degree at most 31. The certificate covers this polynomial space regardless of the particular factorization. Higher degree, nonlinear combinations across heads, and earlier products before the analyzed gap boundary have separate costs and semantics. The blocking construction is standard polynomial evaluation, with related lazy BSGS prior art. [B089 approximation study](089-two-token-logit-lookup.md) · [B168 implementation](168-shared-weighted.md) · [Bossuat et al.](https://eprint.iacr.org/2020/1549)

| Configuration | Serialized key bytes | Cost evidence |
| --- | ---: | --- |
| B168 shared P47 terminal control | 64,493,158 | Archived 206.968 ms marginal median process CPU for the projection |
| B193 depth-five terminal shape | 49,287,686 | Modeled cap savings of 15,205,472 B, precision refuted |
| B177 composed first block | 1,624,303,966 | Archived strong first-block control |
| B177 delayed first-block specialization | 1,602,283,150 | Archived experimental bank |
| B193 depth-five delayed shape | 1,518,394,318 | Modeled cap savings of 83,888,832 B from the delayed bank |
| Paired-complex ingress with delayed B177 | 1,588,651,198 | Modeled cap savings of 13,631,952 B from the delayed bank |

The paired-complex variant forms the real dot from four complex products with two fold rotations and a conjugation. Its exact realification passed 64 deterministic integer cases. The conjugation replaces a high-cap rotation of the same size in B168. In B177, the removed dot rotation by 1024 still serves the Q11 RMS suffix, and conjugation rises from Q12 to Q19. The difference is the size increase between Q11 and Q12 for one singleton key, about 0.85% of the delayed bank. These are serialized-byte calculations from actual cap ancestry. The paired layout has no new CKKS precision, timing or residency measurements. [B168 raw comparison](../../benchmarks/batch-168-shared-weighted-comparison-raw.json) · [B177 raw diagnostic](../../benchmarks/batch-177-delayed-first-layer-diagnostic-raw.json)

## Exact rejection and backend status

The first HiGHS dual-simplex attempt returned `Not Set`. It used the frozen head radii and remains an operational diagnostic. The mathematically equivalent restart substituted \(x_h=alpha_h z_h\) with positive rational \(alpha_h\) from the selected public F40 extrema. Each odd monomial transforms by the nonzero factor \(alpha_h^{2j+1}\), so the substitution is a bijection on each unrestricted odd coefficient space. It preserves the sites, right-hand sides, output contract and candidate functions. The normalized coordinates improve conditioning and have no proposed implementation role. [Original solver receipt](../../benchmarks/batch-193-weighted-depth-five-solver-ds.json)

For the exact equation matrix \(M\), interpret each pinned binary64 reference as its stored dyadic rational and subtract the exact F13 mean. Let \(b\) denote the resulting targets and \(t=\|Ma-b\|_\infty\). The 128 selected pivot rows and the rounded rational matrix \(L\) certify \(\eta=\|I-LM_S\|_\infty\le0.005594681314\) and \(\|L\|_\infty\le166846897.656\). If \(y=\|b_S\|_\infty\) and \(c=\|L\|_\infty/(1-\eta)\), then \(\|a\|_\infty\le c(y+t)\). For the supplied signed weights \(\lambda\), let \(\rho=\|M^\top\lambda\|_1\). The exact dual inequality gives

\[
t\ge
\frac{|\lambda^\top b|-\rho c y}{\|\lambda\|_1+\rho c}.
\]

The exact right-hand side has Q48 floor `153762203525`, already above the gate. HiGHS's conditioned objective was approximately \(5.47623\times10^{-4}\). The decision uses the rational lower bound. Verifying the witness requires no LP solver. Independent review checked the coordinate change and reproduced rejection using separate outward enclosures, with Q48 floor `153762217109`. Subtracting the permitted \(2\times10^{-11}\) target-replay delta also preserves rejection. The result concerns the finite clear reference model. Encrypted approximation error, uniform decoded precision, and joint key security remain separate.

## Reproduction

The checkpoint SHA-256 is `b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`. The frozen statement and generation source are `bcfba9e1b0778b925f41236b57fc1865ce1f90d6` and `af34beedc5fd14b61d270184afe6951a9da00aff`. The exact receipt SHA-256 is `3771f0a9de5a877e2ac74e26296a3f6a29c561471da362857b62a4c73c3f6f26`. The recorded local run used an Apple M1 Max, macOS 27.2.1 arm64, Python 3.12.0, NumPy 2.3.5, SciPy 1.18.1, and HiGHS 1.12.0 under a one-CPU local resource lease. The public fixture permutation is seed-free. No cryptographic draws were needed.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
b193_checkpoint=../prune-fhe/build/session-v2/assets/stories260K.bin
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  --with 'scipy==1.18.1' python -B -m experiments.stories_b193_weighted_depth_five \
  --checkpoint "$b193_checkpoint"
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.stories_b193_weighted_depth_five \
  --verify benchmarks/batch-193-weighted-depth-five.json --checkpoint "$b193_checkpoint"
```

The checkpoint-bound exact replay passed locally. The B193 Go and encryption paths were unexecuted because neither candidate survived its screen. An additional weighted factoring proposal needs a changed basis of functions or an explicitly charged earlier input computation before another CPU trial.
