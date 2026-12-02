# Batch 066 translation packing proof target

Frozen on 2026-12-03 KST after deriving the monomial-projection model
and before proof development. Let G be the finite additive group of
coefficient indices modulo the ring degree. For each query b place its
input feature i at offset X(i)+U(b). Read output coordinate j at
Y(j)+U(b). Each bank coefficient at a fixed cyclic difference provides
one tap label, up to the common negacyclic sign. A nonzero tap cannot
erase a cross-query term when its input and output are single coefficients.
This last statement uses the response to an input that has exactly one
nonzero feature in the other query. A map with sums of input monomials,
decoded combinations of taps, or extra convolutions need not have this
property.

The exact pretrained test counts signed gate/up pairs in the two public
matrices, identifying a pair with its common negation. Distinct pairs
require distinct differences under the declared representation. Hence
the assignment d from feature/output pairs to G is injective. A collision
between the translations of two used differences would place a nonzero
tap at a cross-query probe. Sign changes preserve nonzero coefficients
and cannot make that probe vanish. The following conditional inequality
supplies the lower bound in the declared layout. It does not restrict
general encrypted linear maps or certify any approximate map.

~~~lean
theorem translated_kernel_capacity
    {G B I J A : Type*} [AddCommGroup G] [Fintype G]
    [Fintype B] [Fintype I] [Fintype J] [Zero A]
    (U : B → G) (X : I → G) (Y : J → G)
    (K : G → A) (d : I × J → G)
    (fingerprint : Function.Injective d)
    (difference : ∀ p, d p = Y p.2 - X p.1)
    (nonzero : ∀ p, K (d p) ≠ 0)
    (crossZero : ∀ a b : B, a ≠ b → ∀ p : I × J,
      K ((Y p.2 + U a) - (X p.1 + U b)) = 0) :
    Fintype.card B * (Fintype.card I * Fintype.card J) ≤ Fintype.card G
~~~

The freeze includes no relation between arithmetic magnitude and
approximate accuracy. The inference screen separately tests proximity to
the original pretrained gate/up projections on fixed input cohorts.
The theorem concerns server computation for the same public weights and
input-independent layout. It assumes exact zero cross-query coefficients.
It leaves one-query decoding, mixed encodings, approximate interference
and coefficient-to-slot bridging open.
