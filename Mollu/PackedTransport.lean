import Mathlib.Data.Nat.Init

namespace Mollu.PackedTransport

/-- Reassembling an unsigned field across a word boundary recovers the same
value regardless of the bits preceding or following it. -/
theorem field_after_split (R M D a v tail : ℕ)
    (hR : 0 < R) (_hM : 0 < M) (_hD : 0 < D) (hRM : R ∣ M)
    (ha : a < R) (hv : v < D) :
    let x := a + R * (v + D * tail)
    ((x % M) / R + (M / R) * (x / M)) % D = v := by
  let x := a + R * (v + D * tail)
  change ((x % M) / R + (M / R) * (x / M)) % D = v
  have split : (x % M) / R + (M / R) * (x / M) = x / R := by
    calc
      _ = (x % M + R * ((M / R) * (x / M))) / R :=
        (Nat.add_mul_div_left _ _ hR).symm
      _ = x / R := by
        rw [← Nat.mul_assoc, Nat.mul_div_cancel' hRM, Nat.mod_add_div]
  rw [split]
  dsimp only [x]
  rw [Nat.add_mul_div_left _ _ hR, Nat.div_eq_of_lt ha, Nat.zero_add,
    Nat.add_mul_mod_self_left, Nat.mod_eq_of_lt hv]

/-- Reading only the next machine word discards terms that are multiples of the
field radix when the field fits within the two words. -/
theorem field_after_word_split (R M D a v tail : ℕ)
    (hR : 0 < R) (hM : 0 < M) (hD : 0 < D) (hRM : R ∣ M)
    (ha : a < R) (hv : v < D) (hWord : D ∣ (M / R) * M) :
    let x := a + R * (v + D * tail)
    ((x % M) / R + (M / R) * ((x / M) % M)) % D = v := by
  let x := a + R * (v + D * tail)
  change ((x % M) / R + (M / R) * ((x / M) % M)) % D = v
  have split :
      (M / R) * (x / M) = (M / R) * ((x / M) % M) + ((M / R) * M) * (x / M / M) := by
    calc
      _ = (M / R) * (((x / M) % M) + M * (x / M / M)) :=
        congrArg ((M / R) * ·) (Nat.mod_add_div (x / M) M).symm
      _ = _ := by rw [Nat.mul_add, Nat.mul_assoc]
  have result := field_after_split R M D a v tail hR hM hD hRM ha hv
  change ((x % M) / R + (M / R) * (x / M)) % D = v at result
  obtain ⟨multiple, hMultiple⟩ := hWord
  rw [split, ← Nat.add_assoc, hMultiple, Nat.mul_assoc, Nat.add_mul_mod_self_left] at result
  exact result

-- The five-bit field starts at bit 61 and uses both words.
-- The preceding 61 bits are set, and the arbitrary tail is always nonzero.
example (tail : ℕ) :
    let x := (2 ^ 61 - 1) + 2 ^ 61 * (27 + 2 ^ 5 * (2 ^ 130 + tail))
    ((x % (2 ^ 64)) / (2 ^ 61) + ((2 ^ 64) / (2 ^ 61)) * (x / (2 ^ 64))) %
      (2 ^ 5) = 27 := by
  exact field_after_split (2 ^ 61) (2 ^ 64) (2 ^ 5) (2 ^ 61 - 1) 27
    (2 ^ 130 + tail) (by decide) (by decide) (by decide) ⟨8, by decide⟩
    (by decide) (by decide)

example (tail : ℕ) :
    let x := (2 ^ 61 - 1) + 2 ^ 61 * (27 + 2 ^ 5 * (2 ^ 130 + tail))
    ((x % (2 ^ 64)) / (2 ^ 61) + ((2 ^ 64) / (2 ^ 61)) * ((x / (2 ^ 64)) % (2 ^ 64))) %
      (2 ^ 5) = 27 := by
  exact field_after_word_split (2 ^ 61) (2 ^ 64) (2 ^ 5) (2 ^ 61 - 1) 27
    (2 ^ 130 + tail) (by decide) (by decide) (by decide) ⟨8, by decide⟩
    (by decide) (by decide) ⟨2 ^ 62, by decide⟩

end Mollu.PackedTransport
