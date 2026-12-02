# Batch 060 reallocate the input and reply modulus budgets

Frozen on 2026-12-03 KST before this encrypted pilot. Keep
the exact Batch 059 program, 32 held-out queries, 64 outputs,
packing, three plaintext fields, ring degree 8192 and key
laws. Replace only the ordered ciphertext basis. Use
`Q = (4503599627124737, 562949952847873, 562949952798721)` and
`P = (1152921504606830593)` in each field. The three input
limbs total 150 stored bits per coefficient. The one-limb
exit uses 52 bits. At this degree and lane count the ideal
request-and-reply size is 1,241,088 coefficient bytes, below
the matched CKKS control's 1,245,184-byte ideal floor. These
figures exclude framing and packing work. The ordinary-LWE
screen remains `QP < 2^214`.
[Batch 059](../decisions/batch-059.md) · [Matched CKKS baseline](../decisions/batch-056.md) · [Exact BGV and BFV comparison](https://eprint.iacr.org/2021/204)

The input prefix gains about eleven modulus bits. The exit
prime stays above the sufficient conditional bound for two
successive ordinary BGV modulus drops. Before either drop,
write `R = center_Q(T·phase)` for the complete, pre-decoding
phase coefficient polynomial and let `H = ||s||₁`. If
`||R||∞/Q + T(1+H)(1+1/q1)/(2q0) < 1/2`, both resulting
coefficient representatives are within their centered
intervals. For `H≤8192` and the largest T this permits
`||R||∞/Q < 0.22420`. The premise includes a correct initial
output and the standard scale change at each drop. This
test carries no assumption that the actual nonlinear
pipeline reaches that state.
[Pinned rescale and decoder](https://github.com/tuneinsight/lattigo/tree/v6.2.0/schemes/bgv)

Freeze the exact scalar bound for Lean. Let `q0>0`, `q1,q2>1`,
`T>0`, `H≥0`, `|r|≤R` and let the two signed rounding errors
satisfy `2|rho_i|≤(1+H)(qi−1)` for `i=1,2`. Suppose the exact
integer quotient equations are `q2·u1 = r−T·rho2` and
`q1·u0 = u1−T·rho1`. If
`2R+T(1+H)(q1·q2−1)<q0·q1·q2`, prove
`2|u1|<q0·q1`, `2|u0|<q0` and `q1·q2·u0 ≡ r (mod T)`.
Centering then preserves the quotient representatives. Using
the congruence for decryption assumes coprimality and the
codec's scale change. The theorem takes the coefficient
bounds as premises and does not verify a polynomial sampler.

Generate one fresh ordinary secret per field. Use the actual
encrypted input projections and stock scale-invariant BGV
tensoring at the frozen input prefix. Before relinearization
compare the complete degree-two phase of each of the first
two powers against the independent exact field reference.
Then compare the relinearized result under the same scale.
Only compute the next square after the first raw and
relinearized square pass. Include the fresh-gate oracle as
a separately labeled diagnostic under the same realized
key and plaintext. It is neither an encrypted projection
nor part of an admissible workload.

Execute the full application and score CRT release only if
both raw and both relinearized powers from the projected
gate pass in all three fields. A usable candidate additionally
needs exact release after the two ordinary modulus drops.
Archive the first error and stop this allocation when any
field misses the gate. Close the direct three-field
scale-invariant path at the tested endpoint shape if the
second square still fails. This batch does no timing or
deployment-security comparison.
