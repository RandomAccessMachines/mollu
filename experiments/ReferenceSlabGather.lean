import Mathlib.Data.Nat.Basic

namespace B342Slab

/-- The paired slab source retains separate Q and P limb indices. The flat
    component-major control places its P planes after the active Q prefix. -/
def auxiliaryOffset (n rows q p component row limb coefficient : ℕ) : ℕ :=
  n * ((component * rows + row) * (q + p) + (q + limb)) + coefficient

theorem auxiliary_address (n rows q p component row limb coefficient : ℕ)
    (hn : 0 < n) (hl : limb < p) (hc : coefficient < n) :
    (auxiliaryOffset n rows q p component row limb coefficient / n % (q + p) - q,
     auxiliaryOffset n rows q p component row limb coefficient % n) =
      (limb, coefficient) := by
  have hplane : q + limb < q + p := by omega
  simp [auxiliaryOffset, Nat.mul_add_div hn, Nat.div_eq_of_lt hc,
    Nat.mod_eq_of_lt hplane, Nat.mod_eq_of_lt hc]

#print axioms auxiliary_address

end B342Slab
