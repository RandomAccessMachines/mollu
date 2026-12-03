# Batch 194 · Projective Padé attention misses the RMS interval

Close the diagonal Padé product-denominator route with the current B170 P15 inverse root and a single public rescale. Order ten gives an accurate gain and clear normalized output on the actual model packet. Its projective variance spans more than `8.75e17` in ratio. A two-position certificate rejects the same common-rescale route for every heterogeneous combination of diagonal orders at least two if it meets the existing projection gate. [Frozen roster](194-projective-pade-spec.md) · [Conditioning follow-up](194-projective-pade-conditioning-spec.md) · [Exact receipt](../../benchmarks/batch-194-projective-pade-attention.json)

## Exact pairs and measured reference

For the standard diagonal Padé numerator `P_n`, use its even part `E_n` and odd part `O_n`. The gain `O_n /(2E_n)` is defined on every real input since all even coefficients are nonnegative and `E_n(0)=1`. The numerator for a head is `E_n(U+V)/2+O_n(U−V)/2`, with denominator `E_n`. A balanced tree merges the eight heads using `(a,b)⊕(c,d)=(ad+cb,bd)`. If `D=∏d_h`, `N` is the merged numerator, and `W=N+D·skip`, then `W=D·residual`. The RMS argument is `||W||²/64+εD² = D²v`. This is the positive-denominator identity already proved in Batch 020. The replay checks the actual two implementations of the rational head fold, the identities and the ideal normalization with outward square-root enclosures. [Padé coefficients](https://doi.org/10.1137/09074721X) · [Lean projective identity](../../Mollu/ProjectiveRMSNorm.lean)

The source includes the exact 264 F40 gaps, all 2,112 F13 weighted outputs and the B170 skip and trained RMS weights, including warmup. Error bounds use rational enclosures of the centered sigmoid and exact binary64 reference values. B171's shared projection with the actual encrypted RMS suffix took 838.739 ms diagnostic median process CPU and had 278,943,086 B of serialized keys. No Padé ciphertexts were timed. [B171 comparison](171-shared-rms-pair.md)

| Order | Max gain error | Max projection error | Max ideal RMS component error | Projective variance ratio |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 0.33948 | 0.36012 | 0.36770 | `3.28e10` |
| 3 | 0.36310 | 0.29901 | 0.27537 | `2.55e11` |
| 4 | 0.10092 | 0.07873 | 0.07762 | `6.48e13` |
| 5 | 0.04035 | 0.02844 | 0.02760 | `7.15e14` |
| 6 | 0.01097 | 0.00733 | 0.00714 | `6.83e15` |
| 7 | 0.002658 | 0.001738 | 0.001700 | `3.43e16` |
| 8 | `5.3413e-4` | `4.4142e-4` | `6.5655e-4` | `1.27e17` |
| 9 | `9.1716e-5` | `2.8945e-4` | `6.5656e-4` | `3.66e17` |
| 10 | `1.3513e-5` | `3.0157e-4` | `6.5656e-4` | `8.76e17` |

Orders 9 and 10 belong to the separately frozen follow-up. Order 10 passes the `9e-5` scalar, `5e-4` weighted projection and `2e-3` ideal model RMS gates. The usual residual variance for every order fits `[1/32,1/4]` on the tested valid heads. Multiplication by the **secret-dependent** denominator product causes the transformed interval failure. For order 10, `(162,10)` has projective variance about `0.31569`, while `(259,421)` has variance `2.7639e17` in that representation. Ideal normalization can cancel the denominator without supplying a P15 approximation on those energies.

## Two-position bound for every diagonal order

The coefficients satisfy `c_j = (1/j!)∏_(k<j)(n−k)/(2n−k) ≤ 1/(2^j j!)` and `c₂≥1/12` when `n≥2`. Therefore `1+x²/12≤E_n(x)≤cosh(x/2)≤exp(x²/8)`. At the low row the eight actual `x²` are below eight, so `E_n(x)≤1/(1−x²/8)` there. Multiplying the public bounds gives `D_high≥267012.6658` at `(259,421)` and `D_low≤1.4375852` at `(162,10)`. The componentwise `5e-4` projection contract against B132, followed by the known skip, enforces `v_high≥0.1309902385` and `v_low≤0.1674777650`. The exact ratio `D_high²v_high/(D_low²v_low)` therefore exceeds `2.6982e10` under this same denominator family. It needs to be at most 8 for all energies to fit `[1/32,1/4]` after `α²`. This proof permits each head its own order and fixed positive public denominator scaling. Different gain parameterizations or a paid encrypted normalization have separate conditions.

## Depth and next discriminator

Forming the polynomial and multiplying each head by an independently encrypted value separately gives `ceil(log2 n)+1` depth per head. An optimistic balanced monomial schedule that absorbs one linear value/skip factor gives `ceil(log2(n+1))`. It can insert the skip into one leaf, avoiding a separate critical path for the residual. Both schedules use three more layers for the eight-head pair tree, with three ciphertext products and two relative component rotations per merge stage before key/scale optimization. Order 10 gives seven layers after the gap through the projective residual and six further layers for the existing RMS suffix. The B171 prefix and suffix use six each after the gap. Computing the dot adds one layer in either model. Ideal public coefficient encoding, degree-one relin schedule and unused-slot handling are omitted from this dependency comparison.

One follow-up is to fit a constrained rational approximation whose even denominator stays in a declared positive narrow interval on every head. At a fixed polynomial degree and fixed positive denominator interval, per-sample constraints `(g−η)d ≤ n ≤ (g+η)d` are linear in the numerator and denominator coefficients. The resulting functions must pass the exact product-variance gate on independent data before any encrypted issuance. The current Padé denominators cannot be rescued by one global scale. [Existing RMS domain](170-projected-residual-rms.md)

```sh
python3 tools/research_resources.py run --owner b194-clear --kind experiment \
  --cpu 1 --ram-mib 1024 --wait-seconds 20 -- \
  uv run --offline --no-project --python 3.12 python -B -m experiments.projective_pade_attention |
  diff - benchmarks/batch-194-projective-pade-attention.json
```
