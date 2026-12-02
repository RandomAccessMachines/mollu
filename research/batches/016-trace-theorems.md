# Batch 016 frozen Trace statements

Frozen on 2026-12-02 against reviewed Batch 015 head `8a9990c`.
This specification distinguishes a phase identity, finite union-cost
optimality and the integer remainder selected by the grouped switch.
A counterexample to a local phase equation falsifies its application to
a ciphertext path. The finite selection proof applies to the declared
key identities, inventory and byte function.

## Phase composition

The standard ring has degree 32768 and 128 complex slots. The evaluator
first multiplies by the inverse of 128 in the retained Q basis. The
following theorem starts at the phase immediately after this public
normalization. Let $g_j=5^{2^{7+j}}\bmod 65536$, in the order
`[15873,31745,63489,61441,57345,49153,32769]`.
On coefficient index $i$, assign to index $k=i g_j\bmod (2N)$.
When $k\ge N$, subtract $N$ from the destination and negate its
coefficient. The finite coefficient sum implements this rule as an
additive map $\sigma_j$. All seven Galois elements are odd, so
multiplication by each one permutes the indices modulo the
power-of-two degree. This explains why the coefficient diagnostic
can write one contribution per destination. Additivity uses only the
signed sum. [Native Trace and Galois loop](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go) · [Coefficient phase diagnostic](../../experiments/ckks/controlled_trace_test.go)

`Schedule` is `Fin 7 → Bool`. `false` uses native one-P rotation
and `true` uses grouped exact rotation with the same automorphism.
A `PhaseStep R` holds `sigma : R →+ R`, `rotated : R` and `error : R`.
For each chosen step, `LocalPhases v records` requires that
`rotated = sigma v + error` on the actual current input phase `v`
before checking the remaining steps at `v + rotated`. This is a
per-run statement. The local error can depend on the ciphertext, the
chosen key and the evaluator. Unselected records impose no premise.

`actualRun` folds updates `v + rotated`. `idealRun` folds the
corresponding operators $A_j(x)=x+\sigma_j(x)$.
`propagatedLocal` sums the individual local errors acted on by the
subsequent operators in execution order. Its head term is
`idealRun tail head.error`. The ordered list from `selectedTraceSteps`
uses the fixed $g_j$ and the native/grouped phase records indexed by
the public schedule.

~~~lean
theorem trace_phase_expansion {R : Type*} [AddCommGroup R]
    (records : List (PhaseStep R)) (v u : R)
    (localPhase : LocalPhases v records) :
    actualRun records v - idealRun records u =
      idealRun records (v - u) + propagatedLocal records

theorem seven_step_phase {A : Type*} [AddCommGroup A]
    (schedule : Schedule)
    (rotated errors : Fin 7 → Bool → Fin 32768 → A)
    (v u : Fin 32768 → A) :
    let records := selectedTraceSteps schedule rotated errors
    LocalPhases v records →
      actualRun records v - idealRun records u =
        idealRun records (v - u) + propagatedLocal records
~~~

These theorems compose the real per-step ideal operators and explicit
local phase equations. They operate in any additive coefficient
group, including a retained modulus. The existing `TraceExact` local
lemma supplies the recurrence $e_{j+1}=A_j(e_j)+\delta_j$.
The local contracts, coefficient lifts, norm bounds, decoding and
nonlinear suffix remain separate. The formula gives unit amplification
only if the actual remaining operator product justifies it.

## Finite enumeration and union cost

`catalog` enumerates all Boolean assignments on `Fin 7`.
An identity in `Key` designates compatible realized material, including
source/target secret relationship, basis, Q prefix, orientation and
representation. Equal Galois identifiers can denote distinct material.
`unionKeys resident key schedule` is the union of the resident suffix,
bridge and return inventory with the seven chosen key identities.
`Eligible resident available key schedule` means this union is a
subset of the available inventory. `unionCost bytes resident key
schedule` sums the given byte count once per identity in the union.
`select` uses `List.argmin` on eligible catalog members, with a
computable enumeration that prepends each Boolean to each shorter
assignment. It has no precision predicate. Tie order is outside the
claim.

~~~lean
theorem catalog_complete (schedule : Schedule) :
    schedule ∈ catalog ∧ catalog.card = 128

theorem select_min_union {Key : Type*} [DecidableEq Key]
    (resident available : Finset Key) (key : Fin 7 → Bool → Key)
    (bytes : Key → ℕ) :
    match select resident available key bytes with
    | none => ∀ schedule, ¬ Eligible resident available key schedule
    | some schedule =>
        schedule ∈ catalog ∧ Eligible resident available key schedule ∧
          ∀ other, Eligible resident available key other →
            unionCost bytes resident key schedule ≤ unionCost bytes resident key other
~~~

This is selection within the structural model. Relating the Python
oracle's identities and counts to this model needs the manifest audit
and reference replay. Serialized wrapper overhead can be accounted
for separately from per-key bytes. Observed RSS, runtime and numeric
precision do not enter the theorem.

## Exact CRT centering and lowering

The grouped residue path uses canonical limbs $x_0\in[0,p_0)$
and $x_1\in[0,p_1)$. With $i p_0\equiv1\pmod {p_1}$, its
mixed-radix integer rule is

$$
\Delta=(x_1+p_1-(x_0\bmod p_1))\bmod p_1,\quad
d=(\Delta i)\bmod p_1,\quad r=x_0+p_0d.
$$

The singleton path starts directly from its canonical residue.
`centerCanonical P r` is `if P/2 < r then r-P else r`.
`centeredRemainder P x` applies it to `x % P`.
The integer quotient in the existing
`SparseReturnLowering.lower_integer_phase` can use these component
representatives because each component difference is exactly divisible
by $P$.

~~~lean
theorem canonical_crt_correct (p₀ p₁ a₀ a₁ inv : ℤ)
    (hp₀ : 0 < p₀) (hp₁ : 0 < p₁)
    (ha₀ : 0 ≤ a₀ ∧ a₀ < p₀) (ha₁ : 0 ≤ a₁ ∧ a₁ < p₁)
    (hinv : p₀ * inv ≡ 1 [ZMOD p₁]) :
    let r := canonicalCRT p₀ p₁ a₀ a₁ inv
    0 ≤ r ∧ r < p₀ * p₁ ∧ r ≡ a₀ [ZMOD p₀] ∧ r ≡ a₁ [ZMOD p₁]

theorem center_canonical_correct (P r : ℤ) (hP : 0 < P)
    (odd : P % 2 = 1) (canonical : 0 ≤ r ∧ r < P) :
    let ρ := centerCanonical P r;
    -P < 2 * ρ ∧ 2 * ρ < P ∧ ρ ≡ r [ZMOD P]

theorem centered_remainder_correct (P u : ℤ) (hP : 0 < P) (odd : P % 2 = 1) :
    let ρ := centeredRemainder P u;
    -P < 2 * ρ ∧ 2 * ρ < P ∧ (P ∣ u - ρ) ∧ P * ((u - ρ) / P) = u - ρ

theorem centered_crt_handoff (p₀ p₁ u inv : ℤ)
    (hp₀ : 0 < p₀) (hp₁ : 0 < p₁) (coprime : p₀.natAbs.Coprime p₁.natAbs)
    (hinv : p₀ * inv ≡ 1 [ZMOD p₁]) :
    centerCanonical (p₀ * p₁) (canonicalCRT p₀ p₁ (u % p₀) (u % p₁) inv) =
      centeredRemainder (p₀ * p₁) u
~~~

The handoff requires the actual limbs to equal the residues of the
same accumulator coefficient. Coprimality of the supplied factors
lifts the two congruences to the product modulus. The distinct
pinned primes meet this condition.

The executable witness also applies `lower_integer_phase` with
`ρ₀ i = centeredRemainder P (u₀ i)` and the corresponding `ρ₁`.
It uses a wrapped coefficient term and nonzero error quotient. The
rounding theorem is for the grouped exact path. Native lowering may
use a different representative at a boundary, as the existing native
boundary probes demonstrate. [Go centeredPair](../../experiments/ckks/grouped_switch_test.go) · [Retained-basis lemma](../../Mollu/SparseReturnLowering.lean) · [Native boundaries](../../experiments/ckks/trace_boundary_review_test.go)

For Go, the two-prime reconstruction needs the Montgomery multiply
to return the intended $d$, canonical INTT limbs, the two-word
carry and borrow semantics, and correct target reduction of the
signed result. In the deployed P bases the positive moduli are less
than $2^{63}$, so $x_1+p_1<2^{64}$ and
$x_1+p_1\ge p_1> x_0\bmod p_1$. The reconstruction is less than
$p_0p_1<2^{128}$. Reducing the numerator high word before
`bits.Div64` ensures it is less than the target modulus. Mapping
the surrounding NTT and Montgomery arithmetic to the proved integer
representatives remains a separate representation and refinement task.


## Executable correspondence

| Boundary | Proved arithmetic | Tested implementation and remaining premise |
| --- | --- | --- |
| Trace update | The chosen local switch phase contributes the stated additive residual, acted on by each remaining ideal update | The seven source Galois elements are instantiated in Lean, with the modular inverse-128 normalization outside the proved composition. The encrypted diagnostics establish sampled local and accumulated residuals in Q. |
| Key inventory | Both control bits are covered at every step. The scan returns a minimum-cost eligible union or proves the inventory has no eligible assignment. | The pinned-size fixture uses one shared native Trace identity. Executable receipts supply the actual inventories and byte functions. |
| Two-limb lift | The reconstructed residue is canonical and agrees on both factors. The strict odd midpoint gives a unique centered representative. Coprimality connects consistent limbs to the integer accumulator. | The Go differential test runs the actual exact lifting branch against a shifted Euclidean reference. The arithmetic proof assumes the limb values and modular inverse handed to it. |
| Lowering | The centered representative divides the coefficient difference exactly. The wrapped degree-two witness feeds both remainder premises to `lower_integer_phase`. | The Go differential test runs `lowerAccumulated` with ordinary NTT coefficients and its cached Montgomery inverse. Surrounding key generation, NTT, carry, borrow and Montgomery operations remain outside the proof. |

The Go fixture uses both pinned P bases at degree 256 with all 17
retained Q limbs. Each basis uses 11 test values in two accumulator
components. Across the bases this gives 748 comparisons for the
centered lift and 748 for the exact quotient. The values cover the
odd midpoint, the carry at $2^{64}$, negative magnitudes wider than a
machine word and positive and negative lifts of the same residues.
The Lean fixture anchors the deployed two-prime product with literal
values at the odd midpoint and positive and negative $2^{64}$.

The model fixture runs the complete seven-bit search. In the fixed
one-P-return inventory it finds 3868 MiB with the first choice native
and the remaining six grouped. The arithmetic checks also give
3988 MiB for all native and 4001 MiB for all grouped. The fixture
counts each compatible resident key once. These values model
coefficient bytes. The deployment manifests supply independent
measured storage and RSS evidence.

~~~sh
lake env lean experiments/ReferenceTraceSchedule.lean
(cd experiments/ckks
 GOMAXPROCS=2 go test -p=2 -run '^TestTraceScheduleCenteredLowering$' -count=1 -v .)
~~~

[Lean proof](../../Mollu/TraceSchedule.lean) · [Lean witness](../../experiments/ReferenceTraceSchedule.lean) · [Go differential fixture](../../experiments/ckks/trace_schedule_centering_test.go)
