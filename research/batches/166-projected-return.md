# Batch 166 · Fold coefficient projection into the sparse return

Frozen 2026-12-03 KST after the B165 dense layout trial. Its packed
phase passed through one real batch. The CoeffToSlots transform is
the measured bottleneck. Keep the same degree, BGV input fixture,
aligned coordinates, and fresh weight-32 low switch. Try a restricted
return that performs coefficient selection before the costly FFT.

Let `W=X^16` and `Y=X^4`. Split the centered low components and the
small secret by exponent modulo 16, so `a=Σ_b X^b a_b(W)`, and
similarly for the body `c` and secret `s`. For residues `g=0,1,2`,
put the coefficient of `X^(16j+g)` at `X^(16j+4g)`. This is an exact
linear projection, with other coefficients discarded. In particular

```
D_b(Y) = Σ_(g=0,1,2) Y^g W^[g<b] a_((g-b) mod 16)(W)
project(c + a*s) = Σ_g Y^g c_g(W) + Σ_b D_b(Y) s_b(W).
```

The negative sign when multiplying by `W` across the last subring
coefficient follows from `W^(N/16)=-1`. Publish all sixteen independent
return rows under the dense target, including those whose payload is
zero, in the same public order. Row b has ideal phase `P*s_b(W)+e_b`.
Evaluate each public `D_b`, sum its two high-QP products before
lowering, then add the projected body. This keeps the integer carry
at a protected coefficient on a smaller public support. Error
outside the ideal subring is measured in slots. This construction
does not reduce the degree of either encryption key.

Freeze `Mollu.AlignedTorus.projected_three_sum_kernel` for the
independent fixed-row cost argument. A linear operator `A` and a
scalar `λ` over a field satisfy `(A^[16])(v) = λ • v`. If
`λ^3 ≠ 1`, then `v + A(v) + A(A(v)) = 0` forces `v = 0`.
For diagonal evaluation at a primitive root `ω` of order 8192,
the mask equation is `(I+A+A²)u`, with `A=ωS` and `S^16=ω^-4 I`.
This forces rank 16 when all coefficient coordinates of the
projection are supplied by fixed linear secret-key rows with only
public ring-linear combinations. It does not restrict circuits
with automorphisms, a different output map, or fewer exposed
output coordinates. The root and rank specialization have an
independent exact oracle.

Use the stock sparse CoeffToSlots on `N/8` complex slots with
real repacking. Verify all selected coordinates and the physical
period of the merged real output. Measure fixed-masked complement
error. The short Q basis and 1e-6 turn tolerance are unchanged.
The sixteen published rows, their transforms, scratch, and the
required rotations are paid. Compare with the prior strong capped
dense B165 trial at the same prefix. Treat any new timings as
diagnostic and report the differing slot layouts and key shapes.
Price the deep provisioning structurally. Reject if the protected
phases miss the gate or if the short transport still leaves too
little headroom for a serious gain and value continuation. The
gain, encrypted normalization, and projected-feature layout
conversion remain separate costs.
[Dense control](165-encrypted-lift-and-slots.md) ·
[Sparse encapsulation](https://eprint.iacr.org/2022/024) ·
[SlotsToCoeffs-first bootstrapping](https://eprint.iacr.org/2022/1167) ·
[Restricted coefficient support](https://eprint.iacr.org/2026/1023)

## Result

The exact oracle checks the full signed coefficient map at
degree 16,384 and three smaller rings. It recomputes centered
rounding and the error identity at a toy degree. At primitive
roots modulo the actual base q, the short rise prime, and P,
all sixteen public mask coordinates are independent in the
specified fixed-row model. Lean proves the kernel lemma. The
projection is W-linear and then embeds in the larger Y-subring.
Field-switching and module packing supply the related extraction
and key-switch constructions. The measured contribution is
their restricted composition with the existing aligned producer.
[Field switching](https://eprint.iacr.org/2012/240) ·
[HERMES](https://eprint.iacr.org/2023/1244) ·
[Partial CoeffToSlots](https://doi.org/10.1007/978-981-95-5122-4_2)

All eight packets passed. The worst merged error over four
independent full-ring draws and their warmups was `5.39659e-7`
turns. The unselected magnitude was at most `4.63104e-8`.
The 4,096-slot period was checked at both physical replicas in
the degree-16,384 ciphertext. The sampled return error was
below `3.531e-16` turns. The same nine encrypted operands use
4,721,598 B and the output uses 262,462 B. No value cipher
is in those request counts.

| Measured short profile | Dense, consumer caps | Projected, consumer caps |
| --- | ---: | ---: |
| Dot through masked slots, median process CPU | 178.4285 ms | 144.821 ms |
| High return, median process CPU | 4.0525 ms | 19.5555 ms |
| CoeffToSlots, median process CPU | 156.313 ms | 109.7195 ms |
| Serialized keys | 170,673,592 B | 150,223,920 B |
| Prepared diagonal size model | 73,930,624 B | 48,762,752 B |

The projected return buys a cheaper FFT with sixteen short-profile
rows totaling 25,168,000 B. It uses 24 capped CKKS Galois keys
versus 32. Median CPU is 18.84% lower across these independent
diagnostic transport campaigns.
The projected short bank is still 1.84 times the complete B154
bank. Its Galois keys alone would use 2,604,845,376 B on the
same one-P deep model. The complete B154 control leaves about
97.07 ms after this measured transport. The missing periodic gain,
head/panel layout and actual value computation need that budget,
and the 4,096-slot period must be expanded or tiled at the join.
The high bridge and both modulus profiles retain the same
encryption degree. Concrete joint security remains open at the
short profile. The deep profile was left unallocated.

Stop extending the measured dense or projected one-P transport
to the full gain at this point. Preserve the partial improvement
and require a materially smaller supported trace/transform plan
before spending a deep timing window. In parallel the carry-free
B154 continuation can be strengthened on the unchanged feature
gate before moving it into encrypted normalization.
[Raw projected trial](../../benchmarks/batch-166-projected-full-raw.json) ·
[Review](../reviews/batches-165-166-independent.md) ·
[Replay](../../benchmarks/batches-165-166-slot-transport-replay.json)

## Independent continuation screen

A low trace of order 16 with a different aligned prime can
lay out the same targets for a four-row return. It does not
justify an ordinary one-row raise. The weight-32 counterexample
in the oracle has zero phase modulo q and an actual lifted
phase `qX`. In the intended sparse FFT the first selected real
slot then has between `0.006567697607248479` and
`0.006567697607248517` turns of error. Its physical replica
has the opposite sign. The estimate has exact rational
enclosures and independently checks the nonconstant cyclotomic
phase. Four polyphase rows remove that carry with the existing
secret distribution. Fusing the final mask into the sparse FFT
can remove one modeled plaintext level.

At the continuation depth, the corrected six-key DFT and
four-row return still fail the tested key budget with expanded
native rows. Their optimistic transport alone needs at least
85,721,936 B. Even the grouped-product model with independently
chosen auxiliary bases per key has a lower bound of 82,051,920 B
after adding one necessary high relinearization key in the
specified one-rescale-per-layer harmonic schedule. The latter
uses very large auxiliary bases and omits headers, the gather,
and the value and other application keys. These are costs for
the modeled representations.
The result does not cover seeded wire formats, other layouts,
or different value-function circuits. Keep the corrected
projection as a design reference and change the deep
representation before a full-channel attempt.
[Exact oracle](../../experiments/projected_trace_storage_screen.py) ·
[Storage and carry receipt](../../benchmarks/batch-166-projected-trace-storage-screen.json)
