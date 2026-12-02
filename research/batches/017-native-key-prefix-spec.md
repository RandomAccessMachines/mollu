# Batch 017 frozen native key prefix statement

Frozen on 2026-12-02 against Mollu `cb81a7d` and Lattigo v6.2.0.
Keep the complete ordered Q parameter chain, active Q level, ring
degree, sole auxiliary prime P₀, key identity, and native
zero-bit singleton decomposition fixed. The experiment changes
which realized rows and residue limbs a worker loads.

## Arithmetic model

`Limbs P Q` consists of one P residue in the ring `P` and a
dependent vector with its `i`th Q residue in the ring `Q i`.
The rings may differ. `Bank P Q` maps each singleton row
`i : Fin n` and RLWE component `c : Fin 2` to such a pair.
`Digits P Q` maps each active row to its digit in both bases.
The ambient ring index `n` counts Q limbs. Native level ℓ has
`n = ℓ + 1`.

`restrict h K` retains rows and Q limbs whose index is below the
new count, preserves the P limb of each retained component, and
preserves their order and values. Its result has Q ring family
`fun q => Q (q.castLE h)`. `accumulate K digits c` takes the
dot product independently in the P ring and each Q ring.
`switchAt K digits liftP inverseP c q` returns
`(u_q - liftP q u_P) * inverseP q`, where `(u_P, u_Q)`
is that accumulator. The same deterministic `liftP` is supplied
to both evaluations. This interface allows a native representative
choice and NTT conversion that depend on the active level and P
limb. The arithmetic theorem uses no homomorphism property of
`liftP` and no approximation premise.

~~~lean
theorem prefix_accumulator_and_switch {used cap full : ℕ}
    (useFits : used ≤ cap) (capFits : cap ≤ full)
    {P : Type*} {Q : Fin full → Type*} [Semiring P] [∀ q, Ring (Q q)]
    (key : Bank P Q)
    (digits : Digits P (fun q => Q (q.castLE (useFits.trans capFits))))
    (liftP : (q : Fin used) → P → Q (q.castLE (useFits.trans capFits)))
    (inverseP : (q : Fin used) → Q (q.castLE (useFits.trans capFits))) :
    accumulate (restrict (useFits.trans capFits) key) digits =
      accumulate (restrict useFits (restrict capFits key)) digits ∧
    switchAt (restrict (useFits.trans capFits) key) digits liftP inverseP =
      switchAt (restrict useFits (restrict capFits key)) digits liftP inverseP
~~~

The two sides use the same active count. Lattigo's non-hoisted
one-P gadget product loops over rows 0 through `levelQ`
with one bit slice per row. Its hoisted product uses the same
row count for `levelP = 0` via `BaseRNSDecompositionVectorSize`.
Both use the active Q subrings and the one P subring. The
gadget product reads the stored key's level only for compatibility
and for clamping in `GadgetProduct`. The theorem requires
the cap to leave that clamp inactive at each consumer.
`ModDownQPtoQNTT` converts the accumulator's P residue to
each active Q subring before subtraction and multiplication by
the inverse of P₀. No distinct key generation or modulus-chain
configuration is part of the equality.
[Gadget products](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) ·
[ModDown](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go)

The nonvacuity fixture uses three Q limbs, one P limb, a
proper cap of two rows and a consumer with two active rows.
Distinct nonzero row products and a nonzero P correction affect
the retained output. Trimming below a consumer is excluded by
`useFits`, and changing the retained P limb changes the result in
the fixture. Reusing a Galois element with a different basis,
secret relation, key material or decomposition is outside this
statement.

Native regular and hoisted decomposers supply their own digit
vectors at a fixed active prefix. The correspondence experiment
checks that projected material retains exactly the certified
footprint and that the native evaluator yields bitwise equal
results at real consumer levels. Lean's arithmetic model does
not implement the evaluator's NTT, Montgomery representation,
overflow schedule, aliasing, serialization, consumer discovery,
or cryptographic key distribution.
