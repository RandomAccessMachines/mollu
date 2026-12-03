import Mathlib.Algebra.MvPolynomial.Eval
import Mathlib.Data.Int.ModEq
import Mathlib.Tactic.Linarith
import Mathlib.Tactic.Ring

namespace Mollu.TorusResidue

private theorem eval_modEq {ι : Type*} (P : MvPolynomial ι ℤ) (d : ℤ)
    (left right : ι → ℤ) (h : ∀ i, left i ≡ right i [ZMOD d]) :
    P.eval left ≡ P.eval right [ZMOD d] := by
  induction P using MvPolynomial.induction_on with
  | C a => simp only [MvPolynomial.eval_C]; exact Int.ModEq.refl a
  | add a b ha hb => simpa only [MvPolynomial.eval_add] using ha.add hb
  | mul_X a i ha => simpa only [MvPolynomial.eval_mul, MvPolynomial.eval_X] using ha.mul (h i)

/-- Torus word arithmetic preserves every common divisor congruence on its inputs. -/
theorem polynomial_phase_no_widening {ι : Type*} (P : MvPolynomial ι ℤ) (M d a b : ℤ)
    (left right : ι → ℤ) (divides : d ∣ M)
    (same : ∀ i, left i ≡ right i [ZMOD d]) (distinct : ¬ a ≡ b [ZMOD d]) :
    ¬ ((P.eval left ≡ a [ZMOD M]) ∧ (P.eval right ≡ b [ZMOD M])) := by
  rintro ⟨ha, hb⟩
  exact distinct ((ha.of_dvd divides).symm.trans ((eval_modEq P d left right same).trans (hb.of_dvd divides)))

/-- Nearest integer with the lower half-step included in each rounding cell. -/
def nearestWord (x q : ℤ) : ℤ := (2*x+q) / (2*q)

private theorem nearest_of_window (x q k : ℤ) (hq : 0 < q)
    (lo : -q ≤ 2*(x-q*k)) (hi : 2*(x-q*k) < q) : nearestWord x q = k := by
  unfold nearestWord
  refine (Int.ediv_eq_iff_of_pos (show 0 < 2*q by omega)).mpr ⟨?_, ?_⟩ <;>
    linarith only [lo, hi]

/-- A close prime multiplier preserves the symbol when the induced drift stays in its cell. -/
theorem near_prime_rounding (M t unit p factor m e turn : ℤ) (hM : 0 < M)
    (hUnit : M = t*unit) (hp : p = 1+t*factor)
    (lo : -M ≤ 2*(unit*m+p*e)) (hi : 2*(unit*m+p*e) < M) :
    nearestWord (p*(unit*m+e+M*turn)) M = factor*m+p*turn := by
  have drift : p*(unit*m+e+M*turn)-M*(factor*m+p*turn) = unit*m+p*e := by
    rw [hUnit, hp]
    ring
  apply nearest_of_window _ _ _ hM <;> rw [drift] <;> assumption

/-- Decode the transported coefficient by the native centered reduction and public scale inverse. -/
theorem field_decode_preserved (Q p factor m turn phase inv : ℤ) (hQ : 0 < Q)
    (lo : -Q ≤ 2*(p*phase-Q*(factor*m+p*turn))) (hi : 2*(p*phase-Q*(factor*m+p*turn)) < Q)
    (hScale : inv * (-(Q*factor)) ≡ 1 [ZMOD p]) :
    inv*(p*phase-Q*nearestWord (p*phase) Q) ≡ m [ZMOD p] := by
  rw [nearest_of_window _ _ _ hQ lo hi]
  have residual : p*phase-Q*(factor*m+p*turn) ≡ (-(Q*factor))*m [ZMOD p] := by
    apply Int.modEq_of_dvd
    refine ⟨Q*turn-phase, ?_⟩
    ring
  exact (residual.mul_left inv).trans (by simpa [mul_assoc] using hScale.mul_right m)

end Mollu.TorusResidue
