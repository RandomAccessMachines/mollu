import Mathlib.Algebra.BigOperators.Ring.Finset
import Mathlib.Algebra.BigOperators.Pi
import Mathlib.Data.ZMod.Basic
import Mathlib.Tactic.Ring
import Mathlib.Tactic.Abel

namespace Mollu.ConjugateInvariant

open scoped BigOperators

section NegacyclicRing

variable {A : Type*}

/-- Signed monomial `a * X^z` in `A[X] / (X^n + 1)` represented on `Fin n → A`. -/
def mono [AddCommGroup A] (n : ℕ) [NeZero n] (z : ZMod (2 * n)) (a : A) : Fin n → A :=
  fun j =>
    if z.val < n then
      if z.val = j.val then a else 0
    else
      if z.val - n = j.val then -a else 0

private lemma two_mul_neZero (n : ℕ) [NeZero n] : NeZero (2 * n) :=
  ⟨by have := NeZero.ne n; omega⟩

/-- Every coefficient vector expands as the sum of its signed monomials. -/
theorem expand_mono [AddCommGroup A] (n : ℕ) [NeZero n] (f : Fin n → A) :
    (∑ i : Fin n, mono n (i.val : ZMod (2 * n)) (f i)) = f := by
  haveI := two_mul_neZero n
  funext j
  rw [Finset.sum_apply]
  have hterm : ∀ i : Fin n,
      mono n (i.val : ZMod (2 * n)) (f i) j = if i = j then f i else 0 := by
    intro i
    unfold mono
    have hval : ((i.val : ZMod (2 * n)).val) = i.val := by
      rw [ZMod.val_natCast, Nat.mod_eq_of_lt (by omega)]
    rw [hval, if_pos i.isLt]
    by_cases h : i = j
    · subst h; simp
    · have hv : i.val ≠ j.val := fun heq => h (Fin.ext heq)
      simp [h, hv]
  simp [hterm]

theorem mono_zero [AddCommGroup A] (n : ℕ) [NeZero n] (z : ZMod (2 * n)) :
    mono n z (0 : A) = 0 := by
  funext j
  unfold mono
  simp only [Pi.zero_apply, neg_zero]
  split_ifs <;> rfl

theorem mono_add [AddCommGroup A] (n : ℕ) [NeZero n] (z : ZMod (2 * n)) (a b : A) :
    mono n z (a + b) = mono n z a + mono n z b := by
  funext j
  unfold mono
  simp only [Pi.add_apply]
  split_ifs <;> abel

theorem mono_neg [AddCommGroup A] (n : ℕ) [NeZero n] (z : ZMod (2 * n)) (a : A) :
    mono n z (-a) = -mono n z a := by
  funext j
  unfold mono
  simp only [Pi.neg_apply]
  split_ifs <;> simp

theorem mono_add_half [AddCommGroup A] (n : ℕ) [NeZero n] (z : ZMod (2 * n)) (a : A) :
    mono n (z + (n : ZMod (2 * n))) a = -mono n z a := by
  haveI := two_mul_neZero n
  have hz : z.val < 2 * n := z.val_lt
  have hnpos : 0 < n := NeZero.pos n
  have hval : (z + (n : ZMod (2 * n))).val = (z.val + n) % (2 * n) := by
    rw [ZMod.val_add, ZMod.val_natCast, Nat.mod_eq_of_lt (by omega : n < 2 * n)]
  funext j
  unfold mono
  simp only [Pi.neg_apply, hval]
  by_cases hlt : z.val < n
  · have hmod : (z.val + n) % (2 * n) = z.val + n := Nat.mod_eq_of_lt (by omega)
    rw [hmod, if_pos hlt, if_neg (by omega), Nat.add_sub_cancel]
    split_ifs <;> simp
  · have hmod : (z.val + n) % (2 * n) = z.val - n := by
      have : z.val + n = (z.val - n) + 2 * n := by omega
      rw [this, Nat.add_mod_right, Nat.mod_eq_of_lt (by omega)]
    rw [hmod, if_neg hlt, if_pos (by omega)]
    split_ifs <;> simp

/-- Negacyclic multiplication in `A[X] / (X^n + 1)`. -/
def negMul [CommRing A] {n : ℕ} [NeZero n] (f g : Fin n → A) : Fin n → A :=
  ∑ i : Fin n, ∑ k : Fin n,
    mono n ((i.val : ZMod (2 * n)) + (k.val : ZMod (2 * n))) (f i * g k)

theorem negMul_add_left [CommRing A] {n : ℕ} [NeZero n] (f₁ f₂ g : Fin n → A) :
    negMul (f₁ + f₂) g = negMul f₁ g + negMul f₂ g := by
  unfold negMul
  simp only [Pi.add_apply, add_mul, mono_add, Finset.sum_add_distrib]

theorem negMul_add_right [CommRing A] {n : ℕ} [NeZero n] (f g₁ g₂ : Fin n → A) :
    negMul f (g₁ + g₂) = negMul f g₁ + negMul f g₂ := by
  unfold negMul
  simp only [Pi.add_apply, mul_add, mono_add, Finset.sum_add_distrib]

theorem negMul_neg_left [CommRing A] {n : ℕ} [NeZero n] (f g : Fin n → A) :
    negMul (-f) g = -negMul f g := by
  unfold negMul
  simp only [Pi.neg_apply, neg_mul, mono_neg, Finset.sum_neg_distrib]

theorem negMul_neg_right [CommRing A] {n : ℕ} [NeZero n] (f g : Fin n → A) :
    negMul f (-g) = -negMul f g := by
  unfold negMul
  simp only [Pi.neg_apply, mul_neg, mono_neg, Finset.sum_neg_distrib]

private theorem negMul_sum_left [CommRing A] {n : ℕ} [NeZero n] {ι : Type*}
    (s : Finset ι) (F : ι → Fin n → A) (v : Fin n → A) :
    negMul (∑ x ∈ s, F x) v = ∑ x ∈ s, negMul (F x) v := by
  classical
  induction s using Finset.induction with
  | empty =>
    unfold negMul
    simp [mono_zero]
  | @insert x s hx ih =>
    rw [Finset.sum_insert hx, negMul_add_left, ih, Finset.sum_insert hx]

private theorem negMul_sum_right [CommRing A] {n : ℕ} [NeZero n] {ι : Type*}
    (s : Finset ι) (u : Fin n → A) (G : ι → Fin n → A) :
    negMul u (∑ x ∈ s, G x) = ∑ x ∈ s, negMul u (G x) := by
  classical
  induction s using Finset.induction with
  | empty =>
    unfold negMul
    simp [mono_zero]
  | @insert x s hx ih =>
    rw [Finset.sum_insert hx, negMul_add_right, ih, Finset.sum_insert hx]

private theorem negMul_mono_basis [CommRing A] {n : ℕ} [NeZero n]
    (i k : Fin n) (a b : A) :
    negMul (mono n (i.val : ZMod (2 * n)) a) (mono n (k.val : ZMod (2 * n)) b) =
      mono n ((i.val : ZMod (2 * n)) + (k.val : ZMod (2 * n))) (a * b) := by
  haveI := two_mul_neZero n
  unfold negMul
  have hAt : ∀ (u v : Fin n) (c : A),
      mono n (u.val : ZMod (2 * n)) c v = if u = v then c else 0 := by
    intro u v c
    unfold mono
    have hv : (u.val : ZMod (2 * n)).val = u.val := by
      rw [ZMod.val_natCast, Nat.mod_eq_of_lt (by omega)]
    rw [hv, if_pos u.isLt]
    by_cases h : u = v
    · subst h; simp
    · have hne : u.val ≠ v.val := fun heq => h (Fin.ext heq)
      simp [h, hne]
  simp only [hAt]
  rw [Finset.sum_eq_single i]
  · rw [Finset.sum_eq_single k]
    · simp
    · intro k' _ hk'
      have hne : k ≠ k' := hk'.symm
      simp [hne, mono_zero]
    · intro hk; exact (hk (Finset.mem_univ k)).elim
  · intro i' _ hi'
    have hne : i ≠ i' := hi'.symm
    simp [hne, mono_zero]
  · intro hi; exact (hi (Finset.mem_univ i)).elim

theorem negMul_mono [CommRing A] {n : ℕ} [NeZero n] (z₁ z₂ : ZMod (2 * n)) (a b : A) :
    negMul (mono n z₁ a) (mono n z₂ b) = mono n (z₁ + z₂) (a * b) := by
  haveI := two_mul_neZero n
  have hz₁ : z₁.val < 2 * n := z₁.val_lt
  have hz₂ : z₂.val < 2 * n := z₂.val_lt
  have hcast : ∀ z : ZMod (2 * n), (z.val : ZMod (2 * n)) = z := ZMod.natCast_zmod_val
  by_cases h1 : z₁.val < n <;> by_cases h2 : z₂.val < n
  · have e1 : z₁ = ((⟨z₁.val, h1⟩ : Fin n).val : ZMod (2 * n)) := (hcast z₁).symm
    have e2 : z₂ = ((⟨z₂.val, h2⟩ : Fin n).val : ZMod (2 * n)) := (hcast z₂).symm
    rw [e1, e2]
    exact negMul_mono_basis ⟨z₁.val, h1⟩ ⟨z₂.val, h2⟩ a b
  · let k₂ : Fin n := ⟨z₂.val - n, by omega⟩
    have e1 : z₁ = ((⟨z₁.val, h1⟩ : Fin n).val : ZMod (2 * n)) := (hcast z₁).symm
    have e2 : z₂ = (k₂.val : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
      have : k₂.val + n = z₂.val := by dsimp [k₂]; omega
      rw [← Nat.cast_add, this, hcast]
    rw [e1, e2, mono_add_half, negMul_neg_right, negMul_mono_basis, ← add_assoc, mono_add_half]
  · let k₁ : Fin n := ⟨z₁.val - n, by omega⟩
    have e1 : z₁ = (k₁.val : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
      have : k₁.val + n = z₁.val := by dsimp [k₁]; omega
      rw [← Nat.cast_add, this, hcast]
    have e2 : z₂ = ((⟨z₂.val, h2⟩ : Fin n).val : ZMod (2 * n)) := (hcast z₂).symm
    rw [e1, e2, mono_add_half, negMul_neg_left, negMul_mono_basis,
      show (k₁.val : ZMod (2 * n)) + (n : ZMod (2 * n)) + (z₂.val : ZMod (2 * n)) =
        ((k₁.val : ZMod (2 * n)) + (z₂.val : ZMod (2 * n))) + (n : ZMod (2 * n)) by ring,
      mono_add_half]
  · let k₁ : Fin n := ⟨z₁.val - n, by omega⟩
    let k₂ : Fin n := ⟨z₂.val - n, by omega⟩
    have e1 : z₁ = (k₁.val : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
      have : k₁.val + n = z₁.val := by dsimp [k₁]; omega
      rw [← Nat.cast_add, this, hcast]
    have e2 : z₂ = (k₂.val : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
      have : k₂.val + n = z₂.val := by dsimp [k₂]; omega
      rw [← Nat.cast_add, this, hcast]
    have h2n : (n : ZMod (2 * n)) + (n : ZMod (2 * n)) = 0 := by
      rw [← Nat.cast_add, ← two_mul, ZMod.natCast_self]
    rw [e1, e2, mono_add_half, mono_add_half, negMul_neg_left, negMul_neg_right, neg_neg,
      negMul_mono_basis,
      show (k₁.val : ZMod (2 * n)) + (n : ZMod (2 * n)) +
        ((k₂.val : ZMod (2 * n)) + (n : ZMod (2 * n))) =
        (k₁.val : ZMod (2 * n)) + (k₂.val : ZMod (2 * n)) +
        ((n : ZMod (2 * n)) + (n : ZMod (2 * n))) by ring,
      h2n, add_zero]

/-- Conjugation involution `X ↦ X⁻¹ = -X^(n-1)` on `A[X] / (X^n + 1)`. -/
def tau [AddCommGroup A] {n : ℕ} [NeZero n] (f : Fin n → A) : Fin n → A :=
  fun i => if h : i.val = 0 then f i else -f ⟨n - i.val, by omega⟩

theorem tau_add [AddCommGroup A] {n : ℕ} [NeZero n] (f g : Fin n → A) :
    tau (f + g) = tau f + tau g := by
  funext i
  unfold tau
  simp only [Pi.add_apply]
  split_ifs <;> abel

theorem tau_neg [AddCommGroup A] {n : ℕ} [NeZero n] (f : Fin n → A) :
    tau (-f) = -tau f := by
  funext i
  unfold tau
  simp only [Pi.neg_apply]
  split_ifs <;> simp

theorem tau_sum [AddCommGroup A] {n : ℕ} [NeZero n] {ι : Type*} (s : Finset ι)
    (F : ι → Fin n → A) :
    tau (∑ x ∈ s, F x) = ∑ x ∈ s, tau (F x) := by
  classical
  induction s using Finset.induction with
  | empty =>
    funext i
    unfold tau
    split_ifs <;> simp
  | @insert x s hx ih =>
    rw [Finset.sum_insert hx, tau_add, ih, Finset.sum_insert hx]

theorem tau_involutive [AddCommGroup A] {n : ℕ} [NeZero n] (f : Fin n → A) :
    tau (tau f) = f := by
  funext i
  unfold tau
  by_cases h0 : i.val = 0
  · simp [h0]
  · have hi : i.val < n := i.isLt
    have hsub : n - i.val ≠ 0 := by omega
    have hback : (⟨n - (n - i.val), by omega⟩ : Fin n) = i := by
      apply Fin.ext
      change n - (n - i.val) = i.val
      omega
    simp [h0, hsub, hback]

theorem tau_mono [AddCommGroup A] {n : ℕ} [NeZero n] (z : ZMod (2 * n)) (a : A) :
    tau (mono n z a) = mono n (-z) a := by
  haveI := two_mul_neZero n
  have hz : z.val < 2 * n := z.val_lt
  have hnpos : 0 < n := NeZero.pos n
  funext j
  have hjlt : j.val < n := j.isLt
  unfold tau mono
  by_cases hneg : z = 0
  · subst hneg
    have h0 : (0 : ZMod (2 * n)).val = 0 := ZMod.val_zero
    simp only [neg_zero, h0, if_pos hnpos]
    by_cases hj : j.val = 0
    · simp [hj]
    · have hne : 0 ≠ n - j.val := by omega
      simp [hj, hne, Ne.symm hj]
  · have hzpos : 0 < z.val := Nat.pos_of_ne_zero (fun h => hneg (by
      have := ZMod.natCast_zmod_val z
      rw [h, Nat.cast_zero] at this
      exact this.symm))
    have hnegval : (-z).val = 2 * n - z.val := by
      rw [ZMod.neg_val']
      exact Nat.mod_eq_of_lt (by omega)
    rw [hnegval]
    by_cases hlt : z.val < n
    · have hnotlt : ¬ (2 * n - z.val < n) := by omega
      by_cases hj : j.val = 0
      · rw [dif_pos hj, if_pos hlt, if_neg hnotlt]
        have hne1 : z.val ≠ 0 := by omega
        have hne2 : 2 * n - z.val - n ≠ 0 := by omega
        simp [hj, hne1, hne2]
      · rw [dif_neg hj, if_pos hlt, if_neg hnotlt]
        have hne_eq : (z.val = n - j.val) ↔ (2 * n - z.val - n = j.val) := by omega
        dsimp only
        by_cases hc : z.val = n - j.val
        · rw [if_pos hc, if_pos (hne_eq.mp hc)]
        · rw [if_neg hc, if_neg (mt hne_eq.mpr hc), neg_zero]
    · by_cases hmid : z.val = n
      · have hnotlt : ¬ (2 * n - z.val < n) := by omega
        by_cases hj : j.val = 0
        · rw [dif_pos hj, if_neg hlt, if_neg hnotlt]
          have hsub0 : 2 * n - n - n = 0 := by omega
          simp [hj, hmid, hsub0]
        · rw [dif_neg hj, if_neg hlt, if_neg hnotlt]
          have hne1 : z.val - n ≠ n - j.val := by omega
          have hne2 : 2 * n - z.val - n ≠ j.val := by omega
          dsimp only
          simp [hne1, hne2]
      · have hlt2 : 2 * n - z.val < n := by omega
        by_cases hj : j.val = 0
        · rw [dif_pos hj, if_neg hlt, if_pos hlt2]
          have hne1 : z.val - n ≠ 0 := by omega
          have hne2 : 2 * n - z.val ≠ 0 := by omega
          simp [hj, hne1, hne2]
        · rw [dif_neg hj, if_neg hlt, if_pos hlt2]
          have hne_eq : (z.val - n = n - j.val) ↔ (2 * n - z.val = j.val) := by omega
          dsimp only
          by_cases hc : z.val - n = n - j.val
          · rw [if_pos hc, if_pos (hne_eq.mp hc), neg_neg]
          · rw [if_neg hc, if_neg (mt hne_eq.mpr hc), neg_zero]

/-- `tau` is a ring automorphism of the negacyclic ring `A[X] / (X^n + 1)`. -/
theorem tau_mul [CommRing A] {n : ℕ} [NeZero n] (f g : Fin n → A) :
    tau (negMul f g) = negMul (tau f) (tau g) := by
  have tau_expand : ∀ u : Fin n → A,
      tau u = ∑ i : Fin n, mono n (-(i.val : ZMod (2 * n))) (u i) := by
    intro u
    conv_lhs => rw [← expand_mono n u]
    rw [tau_sum]
    exact Finset.sum_congr rfl fun i _ => tau_mono _ _
  calc
    tau (negMul f g)
        = ∑ i : Fin n, ∑ k : Fin n,
            mono n (-((i.val : ZMod (2 * n)) + (k.val : ZMod (2 * n)))) (f i * g k) := by
          unfold negMul
          rw [tau_sum]
          refine Finset.sum_congr rfl fun i _ => ?_
          rw [tau_sum]
          exact Finset.sum_congr rfl fun k _ => tau_mono _ _
    _ = ∑ i : Fin n, ∑ k : Fin n,
          negMul (mono n (-(i.val : ZMod (2 * n))) (f i))
            (mono n (-(k.val : ZMod (2 * n))) (g k)) := by
          refine Finset.sum_congr rfl fun i _ => Finset.sum_congr rfl fun k _ => ?_
          rw [negMul_mono, neg_add]
    _ = negMul (tau f) (tau g) := by
          rw [tau_expand f, tau_expand g, negMul_sum_left]
          refine Finset.sum_congr rfl fun i _ => ?_
          rw [negMul_sum_right]

/-- The conjugate-invariant subring `R^+ = {f | tau f = f}`. -/
def IsCI [AddCommGroup A] {n : ℕ} [NeZero n] (f : Fin n → A) : Prop :=
  tau f = f

theorem isCI_add [AddCommGroup A] {n : ℕ} [NeZero n] {f g : Fin n → A}
    (hf : IsCI f) (hg : IsCI g) : IsCI (f + g) := by
  unfold IsCI at *
  rw [tau_add, hf, hg]

theorem isCI_mul [CommRing A] {n : ℕ} [NeZero n] {f g : Fin n → A}
    (hf : IsCI f) (hg : IsCI g) : IsCI (negMul f g) := by
  unfold IsCI at *
  rw [tau_mul, hf, hg]

/-- At even degree `2 * h`, any conjugate-invariant polynomial has zero midpoint coefficient
    whenever `2` is non-zero-divisor in `A`. -/
theorem isCI_midpoint_zero [AddCommGroup A] {h : ℕ} [NeZero h]
    (two_inj : ∀ x : A, x + x = 0 → x = 0)
    (f : Fin (2 * h) → A) (hf : IsCI f) :
    f ⟨h, by have := NeZero.pos h; omega⟩ = 0 := by
  haveI := two_mul_neZero h
  let mid : Fin (2 * h) := ⟨h, by have := NeZero.pos h; omega⟩
  have hmid : tau f mid = f mid := congrFun hf mid
  have hne : mid.val ≠ 0 := NeZero.ne h
  have hsub : (⟨2 * h - mid.val, by have := NeZero.pos h; omega⟩ : Fin (2 * h)) = mid := by
    apply Fin.ext
    change 2 * h - h = h
    omega
  unfold tau at hmid
  rw [dif_neg hne, hsub] at hmid
  apply two_inj
  have : f mid + f mid = f mid + (-f mid) := by conv_rhs => rw [hmid]
  rw [this, add_neg_cancel]

/-- Forward negacyclic monomial substitution `X ↦ X^g` on `A[X] / (X^n + 1)`
    (an automorphism whenever `Nat.Coprime g (2 * n)`, in particular for all odd `g` at power-of-two `n`). -/
def galois [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (f : Fin n → A) : Fin n → A :=
  ∑ i : Fin n, mono n ((g : ZMod (2 * n)) * (i.val : ZMod (2 * n))) (f i)

theorem galois_add [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (f₁ f₂ : Fin n → A) :
    galois n g (f₁ + f₂) = galois n g f₁ + galois n g f₂ := by
  unfold galois
  simp only [Pi.add_apply, mono_add, Finset.sum_add_distrib]

theorem galois_neg [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (f : Fin n → A) :
    galois n g (-f) = -galois n g f := by
  unfold galois
  simp only [Pi.neg_apply, mono_neg, Finset.sum_neg_distrib]

theorem galois_sum [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) {ι : Type*} (s : Finset ι)
    (F : ι → Fin n → A) :
    galois n g (∑ x ∈ s, F x) = ∑ x ∈ s, galois n g (F x) := by
  classical
  induction s using Finset.induction with
  | empty =>
    unfold galois
    simp [mono_zero]
  | @insert x s hx ih =>
    rw [Finset.sum_insert hx, galois_add, ih, Finset.sum_insert hx]

private theorem galois_mono_odd [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (hodd : Odd g)
    (z : ZMod (2 * n)) (a : A) :
    galois n g (mono n z a) = mono n ((g : ZMod (2 * n)) * z) a := by
  haveI := two_mul_neZero n
  have hz : z.val < 2 * n := z.val_lt
  have hAt : ∀ (u v : Fin n) (c : A),
      mono n (u.val : ZMod (2 * n)) c v = if u = v then c else 0 := by
    intro u v c
    unfold mono
    have hv : (u.val : ZMod (2 * n)).val = u.val := by
      rw [ZMod.val_natCast, Nat.mod_eq_of_lt (by omega)]
    rw [hv, if_pos u.isLt]
    by_cases h : u = v
    · subst h; simp
    · have hne : u.val ≠ v.val := fun heq => h (Fin.ext heq)
      simp [h, hne]
  have hcast : (z.val : ZMod (2 * n)) = z := ZMod.natCast_zmod_val z
  by_cases hlt : z.val < n
  · let u : Fin n := ⟨z.val, hlt⟩
    have hu : (u.val : ZMod (2 * n)) = z := hcast
    rw [← hu]
    unfold galois
    simp only [hAt]
    rw [Finset.sum_eq_single u]
    · simp
    · intro i _ hi
      have hne : u ≠ i := hi.symm
      simp [hne, mono_zero]
    · intro hmem; exact (hmem (Finset.mem_univ u)).elim
  · let u : Fin n := ⟨z.val - n, by omega⟩
    have hu : z = (u.val : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
      have : u.val + n = z.val := by dsimp [u]; omega
      rw [← Nat.cast_add, this, hcast]
    obtain ⟨m, rfl⟩ := hodd
    have hg_n : ((2 * m + 1 : ℕ) : ZMod (2 * n)) * (n : ZMod (2 * n)) = (n : ZMod (2 * n)) := by
      have h2n : ((2 * n : ℕ) : ZMod (2 * n)) = 0 := ZMod.natCast_self (2 * n)
      calc
        ((2 * m + 1 : ℕ) : ZMod (2 * n)) * (n : ZMod (2 * n))
            = (m : ZMod (2 * n)) * ((2 * n : ℕ) : ZMod (2 * n)) + (n : ZMod (2 * n)) := by
              push_cast; ring
        _ = (n : ZMod (2 * n)) := by rw [h2n, mul_zero, zero_add]
    rw [hu, mono_add_half, galois_neg, mul_add, hg_n, mono_add_half]
    congr 1
    unfold galois
    simp only [hAt]
    rw [Finset.sum_eq_single u]
    · simp
    · intro i _ hi
      have hne : u ≠ i := hi.symm
      simp [hne, mono_zero]
    · intro hmem; exact (hmem (Finset.mem_univ u)).elim

/-- Every odd-exponent Galois automorphism commutes with conjugation `tau`. -/
theorem galois_commutes_tau [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (hodd : Odd g)
    (f : Fin n → A) :
    tau (galois n g f) = galois n g (tau f) := by
  have h1 : tau (galois n g f) =
      ∑ i : Fin n, mono n (-((g : ZMod (2 * n)) * (i.val : ZMod (2 * n)))) (f i) := by
    unfold galois
    rw [tau_sum]
    exact Finset.sum_congr rfl fun i _ => tau_mono _ _
  have h2 : galois n g (tau f) =
      ∑ i : Fin n, mono n ((g : ZMod (2 * n)) * (-(i.val : ZMod (2 * n)))) (f i) := by
    conv_lhs => rw [← expand_mono n f]
    rw [tau_sum, galois_sum]
    refine Finset.sum_congr rfl fun i _ => ?_
    rw [tau_mono, galois_mono_odd n g hodd]
  rw [h1, h2]
  exact Finset.sum_congr rfl fun i _ => by rw [mul_neg]

/-- Every odd-exponent Galois automorphism preserves the conjugate-invariant subring `R^+`. -/
theorem isCI_galois [AddCommGroup A] (n : ℕ) [NeZero n] (g : ℕ) (hodd : Odd g)
    {f : Fin n → A} (hf : IsCI f) :
    IsCI (galois n g f) := by
  unfold IsCI at *
  rw [galois_commutes_tau n g hodd, hf]

section Packing

variable {h : ℕ} [NeZero h]

/-- Multiplication by `X^h` in `A[X] / (X^(2h) + 1)` (the algebraic `i` satisfying `(X^h)^2 = -1`). -/
def mulXh [AddCommGroup A] (f : Fin (2 * h) → A) : Fin (2 * h) → A :=
  haveI := two_mul_neZero h
  ∑ i : Fin (2 * h), mono (2 * h) ((i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) (f i)

theorem mulXh_add [AddCommGroup A] (f g : Fin (2 * h) → A) :
    mulXh (f + g) = mulXh f + mulXh g := by
  haveI := two_mul_neZero h
  unfold mulXh
  simp only [Pi.add_apply, mono_add, Finset.sum_add_distrib]

theorem mulXh_neg [AddCommGroup A] (f : Fin (2 * h) → A) :
    mulXh (-f) = -mulXh f := by
  haveI := two_mul_neZero h
  unfold mulXh
  simp only [Pi.neg_apply, mono_neg, Finset.sum_neg_distrib]

theorem mulXh_sum [AddCommGroup A] {ι : Type*} (s : Finset ι) (F : ι → Fin (2 * h) → A) :
    mulXh (∑ x ∈ s, F x) = ∑ x ∈ s, mulXh (F x) := by
  classical
  haveI := two_mul_neZero h
  induction s using Finset.induction with
  | empty =>
    unfold mulXh
    simp [mono_zero]
  | @insert x s hx ih =>
    rw [Finset.sum_insert hx, mulXh_add, ih, Finset.sum_insert hx]

private theorem mulXh_mono [AddCommGroup A] (z : ZMod (2 * (2 * h))) (a : A) :
    letI := two_mul_neZero h
    mulXh (mono (2 * h) z a) = mono (2 * h) (z + (h : ZMod (2 * (2 * h)))) a := by
  haveI := two_mul_neZero h
  haveI := two_mul_neZero (2 * h)
  have hz : z.val < 2 * (2 * h) := z.val_lt
  have hAt : ∀ (u v : Fin (2 * h)) (c : A),
      mono (2 * h) (u.val : ZMod (2 * (2 * h))) c v = if u = v then c else 0 := by
    intro u v c
    unfold mono
    have hv : (u.val : ZMod (2 * (2 * h))).val = u.val := by
      rw [ZMod.val_natCast, Nat.mod_eq_of_lt (by omega)]
    rw [hv, if_pos u.isLt]
    by_cases he : u = v
    · subst he; simp
    · have hne : u.val ≠ v.val := fun heq => he (Fin.ext heq)
      simp [he, hne]
  have hcast : (z.val : ZMod (2 * (2 * h))) = z := ZMod.natCast_zmod_val z
  by_cases hlt : z.val < 2 * h
  · let u : Fin (2 * h) := ⟨z.val, hlt⟩
    have hu : (u.val : ZMod (2 * (2 * h))) = z := hcast
    rw [← hu]
    unfold mulXh
    simp only [hAt]
    rw [Finset.sum_eq_single u]
    · simp
    · intro i _ hi
      have hne : u ≠ i := hi.symm
      simp [hne, mono_zero]
    · intro hmem; exact (hmem (Finset.mem_univ u)).elim
  · let u : Fin (2 * h) := ⟨z.val - 2 * h, by omega⟩
    have hu : z = (u.val : ZMod (2 * (2 * h))) + ((2 * h : ℕ) : ZMod (2 * (2 * h))) := by
      have : u.val + 2 * h = z.val := by dsimp [u]; omega
      rw [← Nat.cast_add, this, hcast]
    rw [hu, mono_add_half, mulXh_neg,
      show (u.val : ZMod (2 * (2 * h))) + ((2 * h : ℕ) : ZMod (2 * (2 * h))) +
        (h : ZMod (2 * (2 * h))) =
        ((u.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) +
        ((2 * h : ℕ) : ZMod (2 * (2 * h))) by ring,
      mono_add_half]
    congr 1
    unfold mulXh
    simp only [hAt]
    rw [Finset.sum_eq_single u]
    · simp
    · intro i _ hi
      have hne : u ≠ i := hi.symm
      simp [hne, mono_zero]
    · intro hmem; exact (hmem (Finset.mem_univ u)).elim

theorem mulXh_sq [AddCommGroup A] (f : Fin (2 * h) → A) :
    mulXh (mulXh f) = -f := by
  haveI := two_mul_neZero h
  conv_lhs => arg 1; unfold mulXh
  rw [mulXh_sum]
  conv_rhs => rw [← expand_mono (2 * h) f]
  rw [← Finset.sum_neg_distrib]
  refine Finset.sum_congr rfl fun i _ => ?_
  rw [mulXh_mono, add_assoc, ← Nat.cast_add, ← two_mul, mono_add_half]

theorem tau_mulXh [AddCommGroup A] (f : Fin (2 * h) → A) :
    letI := two_mul_neZero h
    tau (mulXh f) = -mulXh (tau f) := by
  haveI := two_mul_neZero h
  have h1 : tau (mulXh f) =
      ∑ i : Fin (2 * h),
        mono (2 * h) (-((i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h))))) (f i) := by
    unfold mulXh
    rw [tau_sum]
    exact Finset.sum_congr rfl fun i _ => tau_mono _ _
  have h2 : -mulXh (tau f) =
      ∑ i : Fin (2 * h),
        -mono (2 * h) (-(i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) (f i) := by
    conv_lhs => arg 1; arg 1; rw [← expand_mono (2 * h) f]
    rw [tau_sum, mulXh_sum, ← Finset.sum_neg_distrib]
    refine Finset.sum_congr rfl fun i _ => ?_
    rw [tau_mono, mulXh_mono]
  rw [h1, h2]
  refine Finset.sum_congr rfl fun i _ => ?_
  have h4h : ((2 * (2 * h) : ℕ) : ZMod (2 * (2 * h))) = 0 := ZMod.natCast_self (2 * (2 * h))
  have hshift : -((i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) =
      (-(i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) +
        ((2 * h : ℕ) : ZMod (2 * (2 * h))) := by
    have hsum : (h : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h))) +
        ((2 * h : ℕ) : ZMod (2 * (2 * h))) = 0 := by
      convert h4h using 1
      push_cast
      ring
    calc
      -((i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h))))
          = -((i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) +
              ((h : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h))) +
                ((2 * h : ℕ) : ZMod (2 * (2 * h)))) := by rw [hsum, add_zero]
      _ = (-(i.val : ZMod (2 * (2 * h))) + (h : ZMod (2 * (2 * h)))) +
            ((2 * h : ℕ) : ZMod (2 * (2 * h))) := by ring
  rw [hshift, mono_add_half]

/-- Two conjugate-invariant polynomials `f, g ∈ R^+` pack into `p = f + X^h g ∈ R`
    and recover cleanly as `p + tau p = f + f` and `-X^h (p - tau p) = g + g`. -/
theorem packTwo_recover [AddCommGroup A] (f g : Fin (2 * h) → A)
    (hf : letI := two_mul_neZero h; IsCI f)
    (hg : letI := two_mul_neZero h; IsCI g) :
    letI := two_mul_neZero h
    let p := f + mulXh g
    p + tau p = f + f ∧ -mulXh (p - tau p) = g + g := by
  haveI := two_mul_neZero h
  dsimp only
  have htp : tau (f + mulXh g) = f - mulXh g := by
    rw [tau_add, hf, tau_mulXh, hg, sub_eq_add_neg]
  constructor
  · rw [htp]; abel
  · rw [htp, show f + mulXh g - (f - mulXh g) = mulXh g + mulXh g by abel,
      mulXh_add, mulXh_sq]
    abel

/-- Any nonzero anti-symmetric (`tau w = -w`) imaginary payload is excluded from `R^+`
    and annihilated by real projection `w + tau w = 0`. -/
theorem imaginary_obstruction [AddCommGroup A] {n : ℕ} [NeZero n]
    (two_inj : ∀ x : A, x + x = 0 → x = 0)
    (w : Fin n → A) (hanti : tau w = -w) (hne : w ≠ 0) :
    ¬ IsCI w ∧ w + tau w = 0 := by
  refine ⟨?_, by rw [hanti, add_neg_cancel]⟩
  intro hci
  apply hne
  funext i
  apply two_inj
  have h1 : tau w i = w i := congrFun hci i
  have h2 : tau w i = -w i := congrFun hanti i
  have h3 : w i = -w i := h1.symm.trans h2
  have h4 : w i + w i = w i + (-w i) := by conv_rhs => rw [← h3]
  rw [h4, add_neg_cancel]

end Packing

end NegacyclicRing

end Mollu.ConjugateInvariant
