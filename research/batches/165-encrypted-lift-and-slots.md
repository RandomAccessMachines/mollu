# Batch 165 · Lift the protected dot into one real slot batch

Frozen 2026-12-03 KST at `8a01b7a2c47cfc06f9631755fd053e1f13a9b113`
after the small carry pilot and before the slot experiment. Keep the
three encrypted F20 queries and paired keys, the F40 dot, and the B163
fused trace. Use its degree 16,384 coefficient geometry, with degree
1,024 as a fixture. Multiply both mod-q components by −10 before the
new boundary. The exact source modulus is `2303098641060364289`.
Keep the actual 256 selected coefficients and the same gap contract.
No source ciphertext may be replaced by an encryption of its clear
phase. There is no word-torus conversion along this path.

The low switch publishes a native base-`2^21` key to a fresh ternary
weight-32 secret at the base q alone. Use separate no-P parameters
and preserve the exact source coefficient secret. An optimistic high
return can use one fresh row `(b*,a*)` under the dense secret at QP,
with phase `P*s_sparse+e`. Its input mask is the lift of one centered
base polynomial `a`. Then the coupled phases before component-wise
modulus reduction obey

```
P b + a b* + (a a*) s_dense = P (b + a s_sparse) + a e  mod QP.
```

The material in the high row is decrypted only by the dense secret.
Charge the Q/P product, the two lowerings, and the actual bank. The
specialization to one base polynomial is a known sparse-return
alternative. Repeat a run with the same realized input via direct
same-key raise to diagnose dense carries. This dense route serves as a
phase-bound control without a normalized deployment comparison.

Freeze `Mollu.AlignedTorus.centered_raise_carry`. If `z = r + q*k`,
`q>0`, `w≥0`, `2|z| ≤ (w+1)(q−1)` and `2|r| ≤ q−1`, then
`2|k| ≤ w+1`. The two magnitude premises come from coefficient-wise
centered lift and the secret's ℓ1 bound. Freeze `carry_second_limb`
for the congruence
`i*(z-r) ≡ k (mod p)` when `i*q ≡ 1 (mod p)` and `z=r+q*k`.
The second-limb diagnostic recovers the centered k for the actual
secret, since the other modulus exceeds twice the possible carry.
Compare every selected integer phase to the signed negacyclic oracle.
Preserve residue and carry quantification before any FFT or private
diagnostic. For sparse weight 32 the deterministic total lift range
is inside `[-16.5,16.5]` in units of q. Include the high return's
observed approximation separately.

The first charged layout arm is dense stock CoeffToSlots with split
real and imaginary, bit-reversed coefficient order, three prime
levels, with coefficient normalization `2^39/q`. Each auxiliary Q prime is
generated downward at 40 bits for the full ring, and P is the
pinned B159 prime. Close the transform gate at a short five-prime
Q prefix, including one paid merge level. Price the same boundary
also at a deep prefix with sixteen 40-bit limbs left for the trial
nonlinear and value continuation. Generate the benchmarked bank
only at the short profile if the deep uncompressed bank's exact
size exceeds four times the composed control's full serialized
bank. This screening decision does not assign a runtime to the
deep profile. Mask the two selected halves
and move the second half disjointly into one real batch. Verify the
actual physical slot order on all outputs and compare the selected
values with the exact lifted sparse phases. An absolute error
of at most `1e-6` in turns (real component and leakage by complex
magnitude) admits a subsequent periodic evaluator. Nonselected
slots must be masked, with the same absolute tolerance around zero.
Charge the immutable ciphertext computation end to end, issuer
preparation, allocations, setup, serialized key rows and masks
separately. Long-prefix cost is diagnostic and lacks a certified
security equivalence. Keep `GOMAXPROCS=2`, `GOGC=100`, and
`GOMEMLIMIT=2000MiB`, with a disjoint warmup and fresh key draws.

Sparse-secret encapsulation, narrow-input return and coefficient-to-slot
decoding are established mechanisms. The question here is the full
cost and precision of applying them to the fused BGV dot. Success
on the phase and slot gates is necessary for this route. Only a
later true periodic gain and encrypted value projection can measure
the gate against the 241.8895 ms composed CKKS comparator.
[Sparse-secret encapsulation](https://eprint.iacr.org/2022/024) ·
[Fourier extension](https://eprint.iacr.org/2026/367) ·
[General functional CKKS](https://eprint.iacr.org/2024/1623) ·
[B154 control](154-encrypted-projection-control.md)

## Result

All four independent full-ring packets and all four warmups met
the `1e-6` turn contract. There were 160 and 96 selected slots in
the two halves. A public shift by 512 merged them without collision.
The maximum selected error after masking and merge was
`9.49760e-7` turns in the capped run, with unselected magnitudes
at most `4.64785e-8`. The low no-P switch kept all sampled
selected gap errors below `1.1e-7` gap units. Full-run timed
absolute sparse carry peaks were 6, 7, 7, and 7. Dense lifts
on the same packets reached 117, 140, 153, and 132. The
Lean bound for the actual weight-32 geometry is 16.

The native high one-row return passed the diagnostic exactly
scaled CRT phase check with error below `2.046e-16` turns.
This is a measured error with pinned Lattigo lowering, which
uses binary64 inside basis extension at centered boundaries.
The centered low lifts at both odd-modulus midpoint residues
are covered by an independent executable regression. The low
key has three base-`2^21` rows at q alone. The high row is
encrypted under the dense key. The joint cycle and remaining
related-key exposures are separate obligations.

The initial stock worker capped its 30 DFT keys at the top
level even though the transforms consume successive primes.
The revised worker uses ten keys each at Q4, Q3, and Q2, plus
two at Q1 for conjugation and merge. Both run the same public
transforms. The short capped bank is 170,673,592 B versus
244,079,832 B for the initial stock allocation. The timings are
separate diagnostic draws. Capped CPU medians were 156.313 ms
for CoeffToSlots and 178.4285 ms from the encrypted operands to
the merged phase. Public transform diagonals alone have a
73,930,624 B serialized-size model. Their encoding, masks,
and key generation are reported separately from the online time.

The deeper profile needs 3,487,808,192 B for its uncompressed
capped Galois keys alone. The basis with that continuation
prefix contains approximately 922 bits including P at degree
16,384. This is geometry only. Neither a deep bank nor a deep
runtime was measured. The capped short bank already exceeds
the complete B154 baseline bank and lacks a periodic function,
value product and downstream model operation. Test projection
before the dense transform in B166.
[Raw capped trial](../../benchmarks/batch-165-slots-full-raw.json) ·
[Initial allocation](../../benchmarks/batch-165-top-capped-slots-full-raw.json) ·
[Projected return](166-projected-return.md)
