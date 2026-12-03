# Batch 086 independent review

## Finite attention screen

The frozen gate is `5e-4` maximum absolute error after the actual
output projection. Each tested rank covers all 262,144 ordered
token pairs and all 64 output features, giving 16,777,216 error
coordinates. For each head the shared residual and unary `V(v)`
cancel in the difference. The remaining error is the approximate
gate error times `V(u)−V(v)`, followed by the actual `W_O`.
[Frozen protocol](../batches/086-two-private-token-rank.md)

I independently parsed the pinned checkpoint, reconstructed RoPE
with real sine and cosine, indexed GQA by its head groups, and
formed attention probabilities with explicit max-shifted softmax.
I applied the truncated SVD to head contexts first and then applied
`W_O`. On macOS ARM64 with Python 3.12.10 and NumPy 2.3.5, all nine
maximum and RMS errors agreed with the recorded values within
`5e-12`, including every worst coordinate. Rank 128 was the best
tested rank. Its maximum was `0.00486410292249` at `(425,329,20)`,
9.728 times the limit. Its RMS was `0.00011710866636`. The smaller
RMS leaves the maximum gate failed. Public all-pair fitting and
evaluation support the fixed checkpoint and two positions. The C
comparison covers the recorded BOS slice. [Raw rank and C receipt](../../benchmarks/batch-086-two-token-rank.json)

The result rejects the nine tested balanced-gauge truncated SVDs.
Truncated SVD targets gate-matrix Frobenius error. A weighted or
maximum-norm fit could optimize the composed `W_O` objective
directly, and different ranks could be allocated across heads.
Different separable kernel models or joint post-projection fits
remain outside this finite test. The measured failures give no
minimum attainable rank for these alternative methods.

## Fixed-point and packing scope

The `(18,20,22)` exponents use the diagnostic quantization-only
allowance. For each product, adding `|a|ε_b+|b|ε_a+ε_aε_b` bounds
its absolute fixed-point displacement. Summing the two terms per
rank, adding the direct unary value's half-unit error and then
charging the `W_O` and residual rounding yields the modeled
`0.0004695389953` quantization upper bound. This budget never makes
the already failed rank eligible.

I checked the CRT products and strict `T>2M` signed-reconstruction
inequality using exact integers. The residual witness has
`M=1,945,360,517,612,768,683`. A single plaintext limb under the
actual `Q[0]=140,737,488,486,401` cannot cover its signed interval.
The first two reported split primes have product
`19,807,040,250,408,114,080,301,121,537`, which covers it. The exact
energy witness needs three limbs under that ceiling. Four limbs
cover the distinct sufficient envelope `64*M_upper²`, where
`M_upper` is the propagated residual bound. These counts depend on
the declared direct signed representation and deferred rounding.
The actual three-prime product lies strictly between `64*M_upper²`
and twice that quantity, so the corresponding nonnegative energy
interval can be covered with three limbs under the same ceiling.
The separate 61-bit sensitivity requires a different `Q[0]` in the
pinned BGV backend, which rejects `T>Q[0]`. The degree-eight domain
witness concerns the chosen grid. Reachability from the quantized
token inputs remains open. [Exact sizing receipt](../../benchmarks/batch-086-two-token-rank.json) ·
[Pinned BGV modulus check](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go#L85)

At rank 128, the unary value increases the padded rank period to
256. This gives eight rank-fold rotations and a padded allocation of
16,384 complex CKKS slots, or the two 16,384-slot rows of each split
BGV limb. The paired complex product's real part equals the difference of the
two real products. The native conjugation doubles it and the public
projection can absorb that factor. Both modeled arms have the same
three logical ingress ciphertexts, including the residual. Each BGV
plaintext limb uses a ciphertext product with relinearization. The
complex CKKS plan uses one for the packed result. Clients derive their
own unary features under the common public model. An
encrypted selector would need a charged unary lookup stage. The
stored exact fixture and width calculations give packing evidence.
Encrypted precision, actual key sharing, memory, runtime and joint
security remain open, and the failed output gate blocks a deployment
comparison. [Packing model and exact fixture](../../experiments/stories_two_token_rank.py)

~~~sh
set -o pipefail
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_two_token_rank \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --b054-trace .check/b054/fresh/stories260k-ffn-trace.json \
  --b082-qualification benchmarks/batch-082-first-layer-qualification.json \
  | diff - benchmarks/batch-086-two-token-rank.json
~~~
