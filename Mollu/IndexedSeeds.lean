import Mathlib.Data.Finset.Card

namespace Mollu.IndexedSeeds

/-- This support bound is conditional on all public context supplied to the deterministic expander. -/
theorem support_bound {Seed Mask : Type*} [DecidableEq Mask]
    (seeds : Finset Seed) (expand : Seed → Mask) :
    (seeds.image expand).card ≤ seeds.card :=
  Finset.card_image_le

end Mollu.IndexedSeeds
