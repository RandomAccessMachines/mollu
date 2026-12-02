import Mathlib.LinearAlgebra.Dimension.Finite

namespace Mollu.AffinePackingRank

/-- An exact linear projection cannot produce more independent columns than it has input coordinates. -/
theorem independent_columns_require_coordinates
    {K : Type*} [Field K] (n k h : ℕ)
    (map : (Fin k → K) →ₗ[K] (Fin h → K))
    (encoded : Fin n → Fin k → K) (column : Fin n → Fin h → K)
    (factorization : ∀ i, map (encoded i) = column i)
    (independent : LinearIndependent K column) :
    n ≤ k := by
  have images : (fun i => map (encoded i)) = column := funext factorization
  have encodedIndependent : LinearIndependent K encoded :=
    LinearIndependent.of_comp map (by simpa only [Function.comp_def, images] using independent)
  simpa only [Fintype.card_fin, Module.finrank_fin_fun] using
    encodedIndependent.fintype_card_le_finrank

end Mollu.AffinePackingRank
