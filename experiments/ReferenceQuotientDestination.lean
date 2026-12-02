import Mollu.QuotientDestination

open Mollu.QuotientDestination

-- Feature 63 reads source 0 through physical lane 16,383.
example :
    let shift := ((0 : ℤ) - 63) % 64
    let destination := (0 - shift) % 16384
    destination % 64 = 63 ∧ (destination + shift) % 16384 = 0 := by
  exact quotient_destination 64 16384 0 63 ⟨256, rfl⟩

-- Source 32 illustrates the non-coprime anchor stride.
example :
    let shift := ((32 : ℤ) - 58) % 64
    let destination := (32 - shift) % 256
    destination % 64 = 58 ∧ (destination + shift) % 256 = 32 := by
  exact quotient_destination 64 256 32 58 ⟨4, rfl⟩
