import Mollu.CertifiedPrecision

namespace Experiments.ReferenceCertifiedPrecision

open Mollu.CertifiedPrecision
open scoped Matrix

/-- Concrete nonvacuity witness: a certified refresh mode at scale U = 10^12
    with real error bound `1.5e-5` (15_000_000 units) is selected by `Mollu.Precision.select`
    for a budget of `2e-4` (200_000_000 units) and suffix gain 4. -/
noncomputable def sampleCertifiedMode : CertifiedMode (10 ^ 12) where
  mode := ⟨15000000, 3, 100⟩
  realError := (15 : ℝ) / 1000000
  realError_nonneg := by norm_num
  sound := by norm_num

def sampleRequest : Mollu.Precision.Request :=
  ⟨⟨4, 10000000⟩, 5000000, 200000000, 2⟩

theorem sample_certified_select_witness :
    Mollu.Precision.select sampleRequest [sampleCertifiedMode.mode] =
      some sampleCertifiedMode.mode := by
  decide

theorem sample_certified_real_guarantee :
    ∃ cm ∈ [sampleCertifiedMode], cm.mode = sampleCertifiedMode.mode ∧
      sampleRequest.depth ≤ cm.mode.restoredDepth ∧
      (4 : ℝ) * ((5 : ℝ) / 1000000 + cm.realError) + (10 : ℝ) / 1000000 ≤
        (sampleRequest.budget : ℝ) / ((10 ^ 12 : ℕ) : ℝ) :=
  certified_select_sound (by positivity) sampleRequest [sampleCertifiedMode]
    sampleCertifiedMode.mode sample_certified_select_witness
    ((5 : ℝ) / 1000000) 4 ((10 : ℝ) / 1000000)
    (by norm_num) (by norm_num [sampleRequest]) (by norm_num [sampleRequest])
    (by norm_num [sampleRequest])

theorem sample_domain_violation :
    |Real.sin (2 * Real.pi * (1 / 2 : ℝ)) / (2 * Real.pi) - (1 / 2 : ℝ)| = 1 / 2 :=
  domain_violation_half_witness

theorem sample_refresh_composition_witness :
    let stages : List (Mollu.RefreshModel.Segment (Fin 1) ℝ) := []
    let k : Fin 1 → ℤ := fun _ => 1
    let m : Fin 1 → ℝ := fun _ => 1 / 100
    let P : ℝ → ℝ := fun x => Real.sin (2 * Real.pi * x) / (2 * Real.pi)
    let evalErr : Fin 1 → ℝ := fun _ => 0
    ‖(Mollu.RefreshModel.run stages ((fun j => P ((k j : ℝ) + m j)) + evalErr) -
        Mollu.RefreshModel.suffix stages *ᵥ m) 0‖ ≤
      Mollu.RefreshModel.rowBound (Mollu.RefreshModel.suffix stages)
        ((fun _ => (2 * Real.pi ^ 2 / 3) * (1 / 100 : ℝ) ^ 3 + 0) + (fun _ => 0)) 0 +
        (Mollu.RefreshModel.errorBounds stages).sum 0 :=
  refresh_total_error_le [] (fun _ => 1) (fun _ => 1 / 100)
    (fun x => Real.sin (2 * Real.pi * x) / (2 * Real.pi)) (fun _ => 0)
    (1 / 100) 0 0
    (fun _ => by norm_num)
    (fun _ => by simp)
    (fun _ => by norm_num)
    (fun _ h => by simp at h) 0

end Experiments.ReferenceCertifiedPrecision
