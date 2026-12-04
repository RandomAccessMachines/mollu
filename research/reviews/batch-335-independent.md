# B335 independent review · Ordinary-LWE screen

Reviewed the freeze `b86d003`, profile binding `345370d`, and interpretation `8a02b5f`. The raw estimator receipt SHA-256 is `447062766f1a1e7e9e4d68173b1a3a4fd17307637c4c8969f1225cd75bae61de`. I independently multiplied each ordered Q basis from the eligible B322 artifact, checked its campaign hash and compiled source, and recovered 64 full-Q, two-component ciphertexts from each request's exact bit length. The record identifies 72 distinct client contexts across all arms, including warmups. The selected arms have separate secrets per request and no P, public encryption key, or evaluation-key bank. The requests supply 64 fresh masks per secret. The deterministic replies contribute no new independent mask draws. [Frozen screen](../batches/335-n8192-ordinary-lwe-spec.md) · [Estimator receipt](../../benchmarks/batch-335-n8192-ordinary-lwe.json) · [Campaign source](../../experiments/quantized/two_stage_b322_n8192_live_square_test.go)

After subtraction of the known encoded message, the constant coefficient gives one ordinary-LWE row per fresh mask. The standard signed reversal and the conjugate-invariant transformation `(a₀,a₁,…,aₙ₋₁) ↦ (a₀,2a₁,…,2aₙ₋₁)` are invertible at the odd realized Q moduli. The CI basis identifies the two symmetric exponents for each nonconstant term in a ring of ambient rank N. The message-slot count of 4,096 therefore does not halve the rank of the mask or the key. Independently exercised Lattigo v6.2.0's standard and conjugate-invariant NTT multiplication at N16 modulo 65,537 using `aᵢ=7i+3`, `sᵢ=i²+2`. The resulting constants, 21,973 and 15,975, agree with the two projection formulas. This was plain ring arithmetic. [B314 projection fixture](../../experiments/stories_b314_security_fairness.py) · [Pinned NTT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ntt.go)

Lattigo's probabilistic `P=2/3` is nonzero density with independent signs, giving nominal thirds over `−1,0,1`. It is the probabilistic sampler rather than the fixed-hit-count version. The default Gaussian sample is accepted inside the magnitude bound 19.2 and then rounded. The resulting support is `[−19,19]`, while the estimator uses nominal `σ=3.2` and assigned integer support bounds. This matches the documented parameters, leaving the exact rounded and truncated law outside the estimate. The local external checkout was clean at `67e4e7d7f658b572128c22698a0fb6226e1e8358`. [Pinned ternary configuration](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler.go) · [Pinned Gaussian sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go)

| Profile | Actual log₂ Q | m=64 | Surrogate primal uSVP bits and embedding d | Surrogate dual bits and reported m |
| --- | ---: | --- | --- | --- |
| Sparse BGV | 152.071869 | Both unavailable at finite cost | 186.572761, `d=15792` | 188.176422, `m=8140` |
| Sized CI | 213.896582 | Both unavailable at finite cost | 128.507107, `d=15837` | 129.833910, `m=8186` |

The 524,288-row sensitivity treats shared-mask rows as IID. The two reported dual sample uses fit that artificial cap and exceed the 64 independent rows by orders of magnitude. Primal reports its embedding dimension, with no explicit returned sample count. At m=64 both dual records return raw `m=+Infinity` and all four requested estimates return infinite or unavailable cost. This is a statement about these two estimator calls and their sample model. It gives no attack-cost lower bound, 128-bit guarantee, ring-aware conclusion, or matched-security B322 performance comparison.

The receipt records eight completed bounded estimator processes on Darwin ARM64 with Python 3.12.16, Sage 10.8, and SciPy 1.16.3. This review recomputed the public inputs and raw cost interpretation and ran the degree-16 arithmetic check. It did not rerun Sage or use ciphertext data.

```sh
python3.12 -B -S -m experiments.b335_lwe_screen --verify
```
