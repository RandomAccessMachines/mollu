import Mathlib.Algebra.Group.Hom.Defs
import Mathlib.Algebra.Order.Ring.Int
import Mathlib.Data.Int.ModEq
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Ring

namespace B334Constant

variable {A R : Type*} [AddCommMonoid A] [Ring R]

/-- Sequential rotate-and-add, retaining each updated state for the next step. -/
def fold (x : A) : List (A →+ A) → A
  | [] => x
  | σ :: rest => fold (x + σ x) rest

/-- A coefficient fixed by all rotations doubles at every fold step. -/
theorem read_fold (read : A →+ R) (x : A) (steps : List (A →+ A))
    (fixed : ∀ σ ∈ steps, ∀ y, read (σ y) = read y) :
    read (fold x steps) = 2 ^ steps.length * read x := by
  induction steps generalizing x with
  | nil => simp [fold]
  | cons σ rest ih =>
      have tail : ∀ τ ∈ rest, ∀ y, read (τ y) = read y := by
        intro τ h y
        exact fixed τ (List.mem_cons_of_mem σ h) y
      rw [fold, ih _ tail, map_add, fixed σ (by simp), List.length_cons, pow_succ]
      simp only [mul_assoc, two_mul, mul_add]

/-- The representative convention used by the zero-mask centered quotient. -/
def centeredRemainder (d tinv x : ℤ) : ℤ := (x * tinv + d / 2) % d - d / 2

/-- Changing the high representative by a multiple of q*d does not change the chosen remainder. -/
theorem same_centered_remainder (d tinv x q k : ℤ) :
    centeredRemainder d tinv (x + q * d * k) = centeredRemainder d tinv x := by
  have distribute : (x + q * d * k) * tinv + d / 2 =
      (x * tinv + d / 2) + q * k * tinv * d := by ring
  unfold centeredRemainder
  rw [distribute, Int.add_mul_emod_self_right]

/-- Exact lowering of congruent high lifts changes the integer quotient by a multiple of q. -/
theorem lower_translate (q d t tinv x k u v : ℤ) (hd : d ≠ 0)
    (original : d * u = x - t * centeredRemainder d tinv x)
    (translated : d * v = (x + q * d * k) - t * centeredRemainder d tinv (x + q * d * k)) :
    v = u + q * k := by
  apply mul_left_cancel₀ hd
  rw [translated, same_centered_remainder, mul_add, original]
  ring

theorem lower_modEq (q d t tinv x k u v : ℤ) (hd : d ≠ 0)
    (original : d * u = x - t * centeredRemainder d tinv x)
    (translated : d * v = (x + q * d * k) - t * centeredRemainder d tinv (x + q * d * k)) :
    u ≡ v [ZMOD q] := by
  rw [lower_translate q d t tinv x k u v hd original translated]
  exact Int.modEq_iff_dvd.mpr ⟨k, by ring⟩

-- Six actual rotate-and-add slots in the abstract constant coordinate.
example (x : ℤ) : fold x (List.replicate 6 (AddMonoidHom.id ℤ)) = 64 * x := by
  simpa using read_fold (AddMonoidHom.id ℤ) x (List.replicate 6 (AddMonoidHom.id ℤ)) (by simp)

-- T=13, the dropped prime is 17, the retained prime is 97, and T⁻¹ mod 17=4.
-- The high lift of 2710 wraps by two complete q*d periods.  The lowered lifts are 164 and -30.
example : (164 : ℤ) ≡ -30 [ZMOD 97] := by
  apply lower_modEq 97 17 13 4 2710 (-2) 164 (-30) (by norm_num) <;>
    norm_num [centeredRemainder]

#print axioms read_fold
#print axioms lower_modEq

end B334Constant
