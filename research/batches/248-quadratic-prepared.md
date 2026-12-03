# Batch 248 · Quadratic slots pass the clear Stories gate and miss the wire gate

The quadratic-field receiver and a fully split base-field control each pass the original `5e-4` real residual gate on all 2,048 prepared Stories260K outputs. The frozen sufficient one-reply phase check yields 60-bit Q thresholds for both, compared with native B247's 55-bit CKKS prime. Each arm has nine physical ciphertext coefficient vectors and no evaluation keys. The fully split control uses a smaller plaintext field and asks for less phase headroom. Neither candidate advances to encryption. [Frozen protocol](248-quadratic-prepared-spec.md) · [Exact receipt](../../benchmarks/batch-248-quadratic-prepared.json) · [Independent review](../reviews/batch-248-independent.md) · [B247 native control](247-direct-prepared-ckks.md)

| Prepared 32-query receiver | Quadratic slots | Fully split slots |
| --- | ---: | ---: |
| Gate-passing quantizers in 25 frozen cases | 8 | 8 |
| Selected fractional bits, gain and difference | 10, 12 | 10, 12 |
| Maximum absolute real model error | `4.76399554e-4` | `4.76399554e-4` |
| Maximum signed real partial numerator | 1,990,048 | 1,489,784 |
| First plaintext prime meeting the centered capacity | 4,030,463 | 3,604,481 |
| Maximum clean decoder argument in coefficient units | 863,022,495,678,544 | 575,911,246,859,110 |
| Sufficient Q threshold for the stated IID Bernstein gate | 774,311,258,782,420,721 | 619,036,425,092,687,381 |
| Bit widths of the sufficient IID and deterministic thresholds | 60, 68 | 60, 68 |

## Layout and exact readout

The product unit is `2^-22` in both selected profiles. Four quadratic lanes hold complex-style head pairs, each with one quarter of the client-merged mean and F13 skip. The fully split layout uses all 16,384 base-field lanes, one per head, and eight equal shares. Each share is rounded once to the selected product lattice. The trusted decoder sums the resulting integers for the same 32 queries and 64 features. Both maximum absolute real errors occur at `(259,421)`, feature 38. The near miss with gain F9 and difference F12 reaches `6.81212195e-4` at `(453,185)`, feature 15. One extension slot's imaginary coordinate exceeds the centered capacity. Its field residue is exact. The contract concerns the signed real coordinates and their sums. [Prepared B219 input and trained skip](219-small-field-receiver-spec.md)

Because `t≡−1 (mod 2N)` in the quadratic case, `X^N+1` factors into quadratics and pairs the odd roots by Frobenius conjugation. The oracle fills both halves by that conjugation, inverts the exact negacyclic transform, and checks that every resulting coefficient is in the base field. It independently multiplies the signed coefficient lifts over the integers by Kronecker substitution and negacyclic folding. The eight-dimensional witness also uses direct signed convolution and Horner evaluation. At full degree, all 8,192 paired or 16,384 split lanes match both issued inputs and ideal product output. The Lattigo v6.2.0 stock BGV constructor requires `v₂(t−1)≥4` for its plaintext ring, so the quadratic profile would need its own plaintext codec around the ordinary RLWE tensor. The fully split field has the native root order. Smart and Vercauteren supply the extension-slot precedent. [SIMD slots](https://eprint.iacr.org/2011/133) · [Pinned plaintext ring setup](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go#L111)

## Phase model and attained failure

For centered integer input polynomials a, b and m and three fresh error polynomials, the ordinary canonical BGV decoder uses the representative of

\[
ab+m+t(a e_b+b e_a+e_m)+t^2 e_a e_b \pmod q.
\]

For fixed coefficient k, `j=(k−i) mod N` is a permutation. Under the assumed independent coefficient errors the summands indexed by `(i,j)` are independent. The two linear terms and their bilinear term have zero pairwise covariance by centering. If each input variance is at most `v=16`, the variance bound is `t² v (||a||₂²+||b||₂²+1)+t⁴ N v²`. Each summand is bounded by `t·19·(||a||∞+||b||∞)+t²·19²`, including the separate offset-error term. The exact integer Bernstein radius satisfies `3r²≥39·(6V+2Br)`. The decoder gate charges the exact clear coefficient maximum plus this radius. The one-reply union bound is `2N exp(−39)<2^-40` without independence across output coordinates. The variance and hard coefficient bound are premises for a symbolic fresh error law. The computed Q thresholds are sufficient for this admission test. [Original BGV arithmetic](https://eprint.iacr.org/2011/277)

One attained box corner uses gain and value errors in `{−1,1}`, with zero error on the mean and skip input. Its signs maximize the integer argument at coefficient zero pair by pair. At pinned `q=36028797017456641` the quadratic witness has argument 354,358,456,611,760,835 and a centered wrap quotient of `+10`. Its field word changes from 669,645 to 3,773,473. The fully split witness has quotient `+8` and changes 1,499,575 to 1,553,639. In both cases only coefficient zero wraps. Exact full-ring evaluation and trusted real readout put all 2,048 features beyond the unchanged gate, with maximum errors 2.96024 and 0.10358 respectively. These are deterministic counterexamples in the modeled coefficient box. Native frequency and the minimum feasible q under a sharper stochastic analysis are open.

Independent review used a separate codec and reconstructed all 50 clear cases and both wrap witnesses. The product term of the stated variance ceiling alone gives the Bernstein radius floor `sqrt(78·t⁴·N·16²)`. At the two minimum admissible t values this exceeds `2.34e17` and `2.93e17` respectively for split and quadratic slots, above the half-width of every 55-bit q. The same sufficient test therefore rejects all passing clear catalog cases, including the ones without a full-ring phase receipt.

## Cost and disposition

B247 already uses one symmetric level-zero tensor and one addition. It transmits 787,386 B of requests and 393,550 B of replies in the native format, including all frame headers. Both modular schedules charge the same nine coefficient vectors, or 1,179,648 coefficient bytes at 64 bits, with no keys or extra ciphertexts. The 55-bit symmetric tight coefficient floor is 1,013,760 B. At the modular symbolic width of 60 bits it would be at least 1,105,920 B. Keep B247 for this tolerated trusted release. B246's exact signed CRT response and the encrypted nonlinear consumers of B210 are separate contracts. Another ordinary BGV drop has no opportunity between the one multiplication and this one-prime decode. Reconsider a modular receiver only when a distinct tensor or codec can reduce the field/noise product with a priced output comparison. [B247 prepared native observations](247-direct-prepared-ckks.md) · [B221 approximation and exact CRT](221-split-residual.md) · [B210 trained block](210-isolated-first-block.md)

## Replay

Frozen revision `d9fe75e`. The exact screen ran on macOS ARM64 with CPython 3.12.12 and a one-CPU cooperative lease `1ad186d7-840c-4386-be1f-433e15da4a6f`. The checked fields, code, cohort and native comparison parameters are public. Exact execution uses no ciphertexts or keys. Native noise, latency, deployment residency and concrete security remain unmeasured for both candidates.

```sh
python3.12 -B -m experiments.stories_b248_quadratic_prepared --verify
```
