import Mathlib.LinearAlgebra.Dimension.Constructions
import Mathlib.Tactic.NormNum
import Mathlib.Tactic.Ring

namespace B324Capacity

/-- An exact raw-dot family recovers each right coordinate by probing a
single left coordinate. A linear sketch of the right input is therefore
injective, even if the decoder can use an arbitrary function. -/
theorem right_sketch_capacity (K G D O H S : Type*) [Field K]
    [Fintype D] [Fintype H] [Fintype S]
    (gain : O → H → G) (right : O → H → D)
    (distinctGain : ∀ o, Function.Injective (gain o))
    (coversRight : Function.Surjective fun p : O × H => right p.1 p.2)
    (sketch : (D → K) →ₗ[K] (S → K))
    (read : (G → K) → (S → K) → O → K)
    (correct : ∀ x y o, read x (sketch y) o = ∑ h, x (gain o h) * y (right o h)) :
    Fintype.card D ≤ Fintype.card S := by
  classical
  have injective : Function.Injective sketch := by
    intro y z same
    funext d
    obtain ⟨⟨o, h⟩, hit⟩ := coversRight d
    change right o h = d at hit
    let probe : G → K := fun g => if g = gain o h then 1 else 0
    have recover (data : D → K) : read probe (sketch data) o = data d := by
      rw [correct]
      calc
        _ = ∑ j : H, if j = h then data (right o j) else 0 := by
          apply Finset.sum_congr rfl
          intro j _
          by_cases sameHead : j = h
          · subst j
            simp [probe]
          · have differentGain : gain o j ≠ gain o h :=
              fun equal => sameHead (distinctGain o equal)
            simp [probe, sameHead, differentGain]
        _ = data d := by simp [hit]
    rw [← recover y, ← recover z, same]
  simpa [Module.finrank_pi] using LinearMap.finrank_le_finrank_of_injective injective

/-- Even with shared gains, both sets of independently quantized
differences must be present in the split-field sketch. -/
theorem two_precision_vectors (K : Type*) [Field K] (blocks slots : ℕ)
    (sketch :
      ((Fin 2 × Fin 32 × Fin 64) × Fin 8 → K) →ₗ[K] (Fin (blocks * slots) → K))
    (read : (Fin 32 × Fin 8 → K) → (Fin (blocks * slots) → K) →
      (Fin 2 × Fin 32 × Fin 64) → K)
    (correct : ∀ x y o, read x (sketch y) o = ∑ h, x (o.2.1, h) * y (o, h)) :
    32768 ≤ blocks * slots := by
  have capacity :=
    right_sketch_capacity K (Fin 32 × Fin 8) ((Fin 2 × Fin 32 × Fin 64) × Fin 8)
      (Fin 2 × Fin 32 × Fin 64) (Fin 8) (Fin (blocks * slots))
      (fun o h => (o.2.1, h)) (fun o h => (o, h))
      (fun _ _ _ equal => congrArg Prod.snd equal) (fun d => ⟨d, rfl⟩) sketch read correct
  simpa using capacity

theorem four_vectors_8192 (blocks : ℕ) (capacity : 32768 ≤ blocks * 8192) : 4 ≤ blocks := by
  omega

theorem eight_vectors_4096 (blocks : ℕ) (capacity : 32768 ≤ blocks * 4096) : 8 ≤ blocks := by
  omega

/-- The direct full sketch satisfies the exact two-branch contract. -/
example (K : Type*) [Field K] :
    ∃ (sketch : ((Fin 2 × Fin 32 × Fin 64) × Fin 8 → K) →ₗ[K]
          ((Fin 2 × Fin 32 × Fin 64) × Fin 8 → K))
      (read : (Fin 32 × Fin 8 → K) →
          ((Fin 2 × Fin 32 × Fin 64) × Fin 8 → K) → (Fin 2 × Fin 32 × Fin 64) → K),
      ∀ x y o, read x (sketch y) o = ∑ h, x (o.2.1, h) * y (o, h) := by
  refine ⟨LinearMap.id, fun x y o => ∑ h, x (o.2.1, h) * y (o, h), ?_⟩
  intro x y o
  rfl

/-- The two unequal-precision quantizer witnesses yield a full span
over every field, independently of how the power of two reduces in it. -/
theorem quantizer_witness_span (K : Type*) [Field K] (a x y : K) :
    ∃ u v : K, u * 0 + v * 1 = x ∧ u * 1 + v * a = y := by
  refine ⟨y - x * a, x, ?_, ?_⟩
  · simp
  · ring

end B324Capacity

#print axioms B324Capacity.two_precision_vectors
