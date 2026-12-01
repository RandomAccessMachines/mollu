# Batch 015 integer lowering target · 2026-12-02

Starting revision `f84206694ab8c7b249b0f234cdc06ac77700c9f0`.
The compact sparse-to-dense return assembles two extended-basis
accumulator components, subtracts the residues represented in the
centered interval, then lowers by the auxiliary product $P$. The
existing retained-ring theorem assumes $P$ is a unit there. It leaves
the integer quotient in the independent oracle to be justified.
[Retained-ring statement](../../Mollu/TraceExact.lean) ·
[Integer oracle](../../experiments/ckks/sparse_return_test.go)

## Frozen statement

For degree $n$, define `productCoeff a b k` by summing $a_i b_j$
over $i+j=k$ and subtracting $a_i b_j$ over $i+j=n+k$.
The indices range over `Fin n`, so this is the coefficient obtained
by one negacyclic fold. Use the following target in namespace
`Mollu.SparseReturnLowering`.

```lean
def productCoeff {n : ℕ} (a b : Fin n → ℤ) (k : Fin n) : ℤ :=
  ∑ i : Fin n, ∑ j : Fin n,
    (if i.val + j.val = k.val then 1 else if i.val + j.val = n + k.val then -1 else 0)
      * a i * b j

theorem lower_integer_phase {n : ℕ} (P Q : ℤ)
    (u₀ u₁ ρ₀ ρ₁ s v e : Fin n → ℤ) (Pnonzero : P ≠ 0)
    (phase : ∀ k, P * Q ∣ u₀ k + productCoeff u₁ s k - (P * v k + e k))
    (remainder₀ : ∀ k, P ∣ u₀ k - ρ₀ k)
    (remainder₁ : ∀ k, P ∣ u₁ k - ρ₁ k) (k : Fin n) :
    (P ∣ e k - ρ₀ k - productCoeff ρ₁ s k) ∧
    (Q ∣ (u₀ k - ρ₀ k) / P + productCoeff (fun j => (u₁ j - ρ₁ j) / P) s k -
      (v k + (e k - ρ₀ k - productCoeff ρ₁ s k) / P))
```

The statement allows arbitrary integer lifts. The two remainder
hypotheses give exact component quotients and the conclusion gives
an exact error quotient. A lifted body added to component zero adds
the same body to the phase on both sides. In the one-row specialization
$e$ represents the shared digit times the sum of the active row errors.

A nonzero wrapped example uses $n=2$, $P=13$, $Q=17$,
$u_0=(200,-31)$, $u_1=(44,-41)$, $\rho_0=(5,-5)$,
$\rho_1=(5,-2)$, $s=(2,3)$, $v=(-2,1)$, $e=(-5,6)$.
The extended phase discrepancy is $(442,0)=2PQ(1,0)$.
The error numerator is $(-26,0)$, the lowered phase is $(30,1)$,
and the formula's phase is $(-4,1)$, so their difference is $(34,0)$.
The executable reference should check this witness.

The proof addresses exact integer divisibility and reduction modulo $Q$.
The backend needs a coprime auxiliary product for its inverse-based RNS
algorithm, a valid active-prefix key aggregate, and correct conversion
between NTT, Montgomery, and signed coefficient representations.
The component congruences are inputs, and strict centered uniqueness is
a separate existing theorem. Uniform decoded error and transcript
security remain open.

## Correspondence

Under CRT, take \(u_i\) to be coefficient lifts of the extended
accumulator components and \(\rho_i\) the lifts returned from their P
residues. In the fixed-prefix aggregate, the active gadget idempotents
sum to one on Q. Use \(v=D\,t\) and \(e=D\sum_j\eta_j\), where \(D\) is
the shared mask lift, \(t\) the source secret, and \(\eta_j\) the row
errors under the target secret. The theorem composes the accumulator
phase with exact component lowering. It holds separately for each
auxiliary basis and its own aggregate of active rows.
[Integer proof](../../Mollu/SparseReturnLowering.lean)

The finite Lean witness exercises both the ordinary and wrapped product
terms, a nonzero multiple of QP in the input equation, and an exact
negative error quotient. The Go regression instead reconstructs sampled
P residues with independent weighted CRT, tests division through
`QuoRem`, and checks every decrypted Q limb against the big-integer
quotient. This evidence covers both auxiliary bases at small degree.
Choice of the runtime lifts, correctness of the key rows, and
equivalence at a different prefix still depend on the relevant
construction and tests.
[Finite witness](../../experiments/ReferenceSparseReturnLowering.lean) ·
[Encrypted checks](../../experiments/ckks/sparse_return_test.go)
