# Batch 025 exact-integer attention feasibility

**Frozen 2026-12-02 from `5db1ab0`.** Compare packed integer and real
arithmetic on Batch 002's score and value contractions. Both return the
raw scores and the same masked value output after each cache update.
This contract has no softmax or private rounded rescale. Keep the
four-query prefill, single-query decode, and retained-pitch decode,
with both positioned and shifted updates to the last two cache rows.

Each input is a signed integer numerator with public denominator 16.
The declared boxes constrain the absolute numerators of Q/K/V to
9, 8 and 11 respectively. With feature width and cache capacity 8,
the score numerator is bounded by 576 and the value numerator by
50,688, at respective public denominators 256 and 4096. Include
saturating cases, padding zeros, and exact logical output checks
through both appends. At degree 8192, the least prime `T ≡ 1 mod 2N`
above twice the largest numerator is 114689. The candidate must
decode exact signed numerators at this `T`. The test checks every
physical lane in the cyclic BGV layout, including the unused row.

Compare stock BGV with rescaling and BGV scale-invariant
multiplication at the existing CKKS Q/P primes and sampler. The CKKS
controls include the Batch 002 schedule and removal of the final
mask rescale. Require finite complex error at most `1e-5` in real
output units. Report output scales and levels as well as serialized
key bytes. The exact-integer path has to charge scale conversion
and layout work when other layers consume the outputs. The present
test is a feasibility and resource census. It does not claim an
equal-security or timing win.

Exact private floor-by-two on 256 consecutive inputs over an odd
prime field above 255 is a continuation barrier for a single-word
arithmetic circuit. The second forward difference is `(-1)^x`
and the 255th is `(-2)^253 (-1)^x`, which is nonzero. Polynomial
degree is at least 255. Restricting other inputs to constants leaves
degree at most `2^d` after `d` ciphertext multiplication layers.
This lower bound applies without auxiliary encrypted bits, functional
bootstrapping, or approximation. Test an explicit field witness
before extending the exact-integer path across a quantization boundary.

Public scale tracking and polynomial networks over an integer model
are established. This batch identifies the work and scaling
constraints of this contract. [BGV](https://eprint.iacr.org/2011/277) ·
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.pdf) ·
[Functional bootstrapping](https://eprint.iacr.org/2021/1135)
