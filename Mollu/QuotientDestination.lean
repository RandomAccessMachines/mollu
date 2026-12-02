import Mathlib.Data.Int.ModEq

namespace Mollu.QuotientDestination

/-- Reduce the rotation modulo the desired output period, then retain its source. -/
theorem quotient_destination (d n s k : ℤ) (hd : d ∣ n) :
    let shift := (s - k) % d
    let destination := (s - shift) % n
    destination % d = k % d ∧ (destination + shift) % n = s % n := by
  dsimp
  constructor
  · rw [Int.emod_emod_of_dvd _ hd, Int.sub_emod_emod]
    congr 1
    omega
  · rw [Int.emod_add_emod, Int.sub_add_cancel]

end Mollu.QuotientDestination
