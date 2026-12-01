import Mollu.Phase
import Mathlib.Data.Fintype.Prod
import Mathlib.Data.Int.ModEq

namespace Mollu.MaskReuse

def recover (q d b₀ b₁ : ℤ) : ℤ :=
  (centered q (b₁ - b₀) + d / 2) / d

private theorem centered_eq_of_modEq {q x y : ℤ} (h : x ≡ y [ZMOD q]) :
    centered q x = centered q y := by
  unfold centered
  exact congrArg (fun z => z - q / 2) (h.add (Int.ModEq.refl (q / 2)))

/-- Modular residues of a shared-mask row pair disclose the bounded coefficient. -/
theorem recover_residues (q d M E masked t e₀ e₁ : ℤ)
    (target : -M ≤ t ∧ t ≤ M) (noise : -2 * E ≤ e₁ - e₀ ∧ e₁ - e₀ ≤ 2 * E)
    (odd : q % 2 = 1) (noWrap : 2 * (d * M + 2 * E) < q) (gap : 4 * E < d) :
    recover q d ((-masked + t + e₀) % q) ((-masked + (d + 1) * t + e₁) % q) = t := by
  let a := -masked + t + e₀
  let b := -masked + (d + 1) * t + e₁
  have congruence := (Int.mod_modEq b q).sub (Int.mod_modEq a q)
  have diff : b - a = d * t + (e₁ - e₀) := by dsimp [a, b]; ring
  change (centered q (b % q - a % q) + d / 2) / d = t
  rw [centered_eq_of_modEq congruence, diff,
    centered_bounded_digit q d M E t (e₁ - e₀) (by omega) target noise odd noWrap]
  exact round_bounded_digit d E t (e₁ - e₀) gap noise

end Mollu.MaskReuse

namespace Mollu.MaskGame

abbrev Small := Fin 3 × Fin 3
abbrev Outcome := (Bool × Small) × (Small × Small)

def signedDigit (x : Fin 3) : ℤ := (x.val : ℤ) - 1

def digits (x : Small) : ℤ × ℤ := (signedDigit x.1, signedDigit x.2)

def negacyclic (s t : ℤ × ℤ) : ℤ × ℤ :=
  (s.1 * t.1 - s.2 * t.2, s.1 * t.2 + s.2 * t.1)

def payload (branch : Bool) (s : Small) : ℤ × ℤ :=
  if branch then negacyclic (digits s) (digits s) else (0, 0)

def coefficientRow (power masked t e : ℤ) : ℤ :=
  (-masked + power * t + e) % 31

def row (power : ℤ) (masked t e : ℤ × ℤ) : ℤ × ℤ :=
  (coefficientRow power masked.1 t.1 e.1, coefficientRow power masked.2 t.2 e.2)

def observed (mask : ℤ × ℤ) (draw : Outcome) : (ℤ × ℤ) × (ℤ × ℤ) :=
  let masked := negacyclic mask (digits draw.1.2)
  let t := payload draw.1.1 draw.1.2
  (row 1 masked t (digits draw.2.1), row 7 masked t (digits draw.2.2))

def extract (rows : (ℤ × ℤ) × (ℤ × ℤ)) : ℤ × ℤ :=
  (MaskReuse.recover 31 6 rows.1.1 rows.2.1, MaskReuse.recover 31 6 rows.1.2 rows.2.2)

def wins (mask : ℤ × ℤ) (draw : Outcome) : Bool :=
  decide (extract (observed mask draw) ≠ (0, 0) ↔ draw.1.1 = true)

private theorem digit_bound : ∀ e : Fin 3, -1 ≤ signedDigit e ∧ signedDigit e ≤ 1 := by
  decide

private theorem payload_bound : ∀ (branch : Bool) (s : Small),
    (-2 ≤ (payload branch s).1 ∧ (payload branch s).1 ≤ 2) ∧
    (-2 ≤ (payload branch s).2 ∧ (payload branch s).2 ≤ 2) := by
  decide

private theorem recover_coefficient (masked t : ℤ) (e₀ e₁ : Fin 3)
    (bound : -2 ≤ t ∧ t ≤ 2) :
    MaskReuse.recover 31 6 (coefficientRow 1 masked t (signedDigit e₀))
      (coefficientRow 7 masked t (signedDigit e₁)) = t := by
  have left := digit_bound e₀
  have right := digit_bound e₁
  simpa [coefficientRow] using MaskReuse.recover_residues 31 6 2 1 masked t
    (signedDigit e₀) (signedDigit e₁) bound (by omega) (by decide) (by decide) (by decide)

theorem extract_observed (mask : ℤ × ℤ) (draw : Outcome) :
    extract (observed mask draw) = payload draw.1.1 draw.1.2 := by
  have bound := payload_bound draw.1.1 draw.1.2
  apply Prod.ext
  · exact recover_coefficient _ _ _ _ bound.1
  · exact recover_coefficient _ _ _ _ bound.2

def idealWins (bs : Bool × Small) : Bool :=
  decide (payload bs.1 bs.2 ≠ (0, 0) ↔ bs.1 = true)

/-- The draw is uniform over branch, secret, and both error vectors.
    Count wins for every fixed public mask, keeping the denominator explicit. -/
theorem balanced_challenge_count (mask : ℤ × ℤ) :
    ((Finset.univ : Finset Outcome).filter (fun draw => wins mask draw = true)).card = 1377 ∧
      Fintype.card Outcome = 1458 := by
  refine ⟨?_, by norm_num [Outcome, Small, Fintype.card_prod]⟩
  let good := (Finset.univ : Finset (Bool × Small)).filter (fun bs => idealWins bs = true)
  have hfilter : ((Finset.univ : Finset Outcome).filter (fun draw => wins mask draw = true)) =
      good ×ˢ (Finset.univ : Finset (Small × Small)) := by
    ext draw
    simp [good, wins, idealWins, extract_observed]
  have good_count : good.card = 17 := by decide
  rw [hfilter, Finset.card_product, good_count, Finset.card_univ]
  norm_num [Small, Fintype.card_prod]

end Mollu.MaskGame
