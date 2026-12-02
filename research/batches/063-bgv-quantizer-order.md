# Batch 063 test whether a different last rounding can repair Batch 060

Frozen on 2026-12-03 KST after the Batch 060 failure at its
second raw square and before checking the proposed repair.
Use the archived raw fourth-power stages at the same inputs,
secret bound, modulus product, metadata scale and expected
encoded result. The single change considered here is replacing
the componentwise scale-invariant quantizer `T·round(C/Q)` by
`round(T·C/Q)` for integer coefficients of the unreduced
degree-two component products `C`. The first square and its
rotation, multiplication and key history stay fixed.
[Batch 060](060-rebalanced-bgv-ffn.md) · [CKKS alternative benchmark](056-matched-blocked-complex-ffn.md) · [BGV and BFV comparison](https://eprint.iacr.org/2021/204)

In the pinned implementation the auxiliary tensor basis is
eliminated by a centered division by Q before multiplying by T.
For odd Q, splitting `C = Q·round(C/Q)+r` gives the exact change
`round(T·r/Q)` with `|r|≤(Q−1)/2`. At odd T, each coefficient
of each component changes by at most `(T−1)/2`. With integer
secret `s` and `H=||s||₁`, each coefficient of the physical
phase can therefore change by at most
`B=((T−1)/2)(1+H+H²)`. The argument uses an exact quotient at
the component interface. It assumes the pinned basis lifts and
reductions realize that quotient modulo Q.
[Pinned quantizer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1050) · [Centered basis lowering](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L177)

Freeze the integer phase theorem for a single coefficient.
Let `q>0` be odd, `t>0` be coprime to q, `0≤m<t`, `2|d|<q`,
and `|change|≤B`. The input d is the centered difference
between the ordinary raw physical phase and the correctly
encoded phase `t⁻¹ m mod q`. If
`q + 2 t (B+1) < 2t |d|`, prove that
`center_q(m+t(d+change)) ≢ m (mod t)` for every permissible
change. This threshold handles the closest representative
on the modular circle. It ranges over either sign of the
largest observed centered difference. Exact batched decoding
implies the corresponding coefficient congruence, since both
the scale and the batching transform are invertible here.

Check the integer quantizer identity on a deterministic signed
fixture, then evaluate the theorem's strict integer gate for
the actual three archived residual maxima, using the uniform
ternary support bound `H≤8192`. Close this repair for a field
if any observed raw coefficient crosses that gap. A passing
gap proves that testing the modified quantizer on the same
input cannot rescue exactness. Keep earlier quantizer changes,
other tensor input bases, polynomial circuits and profiles
outside this local claim. This is a certificate on the archived
tensors and a separate deterministic quantizer test.
