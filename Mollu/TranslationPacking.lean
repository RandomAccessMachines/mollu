import Mathlib.Data.Fintype.Prod
import Mathlib.Tactic.Abel

namespace Mollu.TranslationPacking

/-- Nonzero taps in a common translated layout occupy disjoint residue sets across queries. -/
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
    Fintype.card B * (Fintype.card I * Fintype.card J) ≤ Fintype.card G := by
  let f : B × (I × J) → G := fun (b, p) => d p + U b
  have injective : Function.Injective f := by
    rintro ⟨a, p⟩ ⟨b, q⟩ h
    change d p + U a = d q + U b at h
    have sameQuery : a = b := by
      by_contra distinct
      have probe : (Y p.2 + U a) - (X p.1 + U b) = d q := by
        calc
          _ = (Y p.2 - X p.1) + U a - U b := by abel
          _ = (d p + U a) - U b := by rw [difference p]
          _ = d q := by rw [h, add_sub_cancel_right]
      have zero := crossZero a b distinct p
      rw [probe] at zero
      exact nonzero q zero
    subst b
    exact congrArg (fun r => (a, r)) (fingerprint (add_right_cancel h))
  simpa only [Fintype.card_prod] using Fintype.card_le_of_injective f injective

end Mollu.TranslationPacking
