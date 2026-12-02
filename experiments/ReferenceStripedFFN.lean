import Mollu.StripedAffine
import Mollu.ResidueFold

open scoped BigOperators

private def feature (i : ℕ) : ℕ := i % 4 + 1
private def weight (i : ℕ) : ℕ := 2 * i + 1

private def anchored (row : ℕ) : ℕ :=
  ∑ i ∈ Finset.range 2,
    ((if row % 2 = 0 then weight i else weight (i + 2)) * feature (row * 2 + i) +
     (if row % 2 = 0 then weight (i + 2) else weight i) * feature (row * 2 + i + 2))

example : anchored 2 = 50 ∧ anchored 3 = 50 := by decide

private def sparseOrbit (i : ℕ) : ℕ :=
  if i % 8192 = 63 then 2 else if i % 8192 = 8191 then 5 else 0

example : Mollu.ResidueFold.fold 64 7 sparseOrbit 8191 = 7 ∧
    Mollu.ResidueFold.fold 64 7 sparseOrbit 63 = 7 ∧
    Mollu.ResidueFold.fold 64 7 sparseOrbit 8190 = 0 := by decide

example : (33 * (64 * 2 + (33 * 63) % 64)) % 64 = 63 :=
  Mollu.ResidueFold.odd_stride_residue 2 63
