# Batch 140 · Very sparse signed lift for the terminal head mask

Freeze this follow-up after the B139 direct receipt. The
direct F25 circuit is exact through `head_local`, but the
Q0 mask loses all 16,384 slots in both checked packets.
Test whether moving the head index to the fast direction
and using a short public lift closes the actual backend
gate. Set `column = h + 4*q + 128*g`, where `h` is the head
within the row, `q` is the query and `g` is the feature.
All lookup and stencil rotations are multiples of 128.
Use head gathers `1,2` and reverse broadcasts `−1,−2`.
Retain row swap and the all-slot result.

The mask now has period four in each row. Encode head-zero
at the public scale `d=4,651,856` in the F25 ring, center
each resulting coefficient, multiply by `t⁻¹` modulo Q0,
and apply the native NTT. The effective multiplicative
lift must have seven nonzero coefficients in degrees
divisible by 2,048, absolute sum 1,495,138 and maximum
magnitude 1,162,964. The modular scale was found from an
exact short representative search. A global norm optimum
is outside the claim. Independently compare all logical
mask values and the actual native coefficients.

Issue right operands at scale `q1*d⁻¹ mod t` and mean at
`d⁻¹ mod t`. The first product and first rescale remain
as in B139. After the second rescale, the `d⁻¹` scale
passes through gathering. Multiplication by the scaled
mask restores the terminal scale to one. No additional
normalization is charged or performed. Computation on
the actual ciphertexts must agree at every checkpoint
with the same independent F25 values under the new slot
permutation. Preserve all 16,384 output slots and the
`1/2000` accuracy gate against the same features.

Use the B139 ciphertext basis for the first fresh key
draw. If that profile still wraps, one headroom control
uses Q in order `576460752306339841, 576460752304439297,
576460752304832513` with the original P. These are fixed
before sampling the B140 results. The latter two are the
B136 wider control primes. The first is the next splitting
prime, increasing the terminal centered margin without
raising depth or key counts. Compare each profile to the
same oracle and preserve the failed samples. This is an
untimed backend diagnostic. Further work on composed
lookups requires a passing all-slot mask profile.

[B139 first pilot](139-encrypted-bin-local-pilot.md) ·
[BGV encoder at v6.2.0](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go) ·
[Masked slot operations in HElib](https://eprint.iacr.org/2014/106)
