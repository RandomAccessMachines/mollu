# Batch 300 · Frozen first-drop capacity test over public phase offsets

Frozen 2026-12-04 KST after a public rational arithmetic
scout, before Lean elaboration and the executable check.
Retain the exact B295 paid amplitude, F24 scale,
B291 first divisor 86,867,969, and 5e-4 accuracy gate.
Consider all real public offsets p in [0,1] and positive
integer gains m ≤ 4. The normalized constant input for
energy e and carry I is (I+a·e)/18. The encoder rounds this
value at F24, then subtracts a separate rounded F24 p/18.
The only input-dependent state of the subsequent scalar
decoder is the integer nearest quotient of
m·(2t²−F²) by the same first divisor. Give the decoder
the offset and gain as public parameters and allow any
deterministic map from the retained word to a complex value.
The zero-mask constant scalar restriction suffices to refute
uniform correctness of this interface.

Choose 64 target values 56568/10000 − j·1001/1000000
for j=0,…,63. Decode these targets back to exact energies
e=(64/target²−9)/7. For every p choose the carry nearest
to p−a·e₀, with an arbitrary midpoint convention. This lies
inside the original admitted carry range. The change across
the energy grid and both independent rounding errors give
bounds H=466696 on the shifted magnitude and D=662 on the
diameter. For the signed-word model those bounds are checked
by exact rational arithmetic. Check scalar modular headroom
on the frozen Q prefixes. The primary claim fails if the
targets are not strictly separated by twice the gate, the
capacity bound does not apply to the admitted constant
inputs, or there are at least 64 possible first words.

Freeze the following Lean interfaces, which formalize the
integer and decoding part of the argument. The concrete
rational interval calculation is a separate executable
certificate.

```lean
namespace Mollu.FirstDropCapacity

def roundedSquare (gain divisor bias x : ℤ) : ℤ :=
  (gain * (2 * x ^ 2 - bias) + divisor / 2) / divisor

theorem rounded_square_diameter
    (gain divisor bias H D x y : ℤ)
    (hd : 0 < divisor) (hg : 0 ≤ gain)
    (hx : |x| ≤ H) (hy : |y| ≤ H) (hxy : |x - y| ≤ D) :
    |roundedSquare gain divisor bias x - roundedSquare gain divisor bias y| ≤
      (4 * gain * H * D) / divisor + 1

theorem separated_decoder_capacity {n : ℕ}
    (word : Fin n → ℤ) (target : Fin n → ℂ) (decode : ℤ → ℂ)
    (span : ℕ) (tolerance : ℝ)
    (separated : ∀ i j, i ≠ j → 2 * tolerance < ‖target i - target j‖)
    (diameter : ∀ i j, |word i - word j| ≤ (span : ℤ))
    (tooSmall : span + 1 < n) :
    ∃ i, tolerance < ‖decode (word i) - target i‖

end Mollu.FirstDropCapacity
```

Report the resulting necessary scale as an exact bound on
this first-state-only decoder. Exclude shifted polynomials
that retain a second input-dependent state, different
normalizations or moduli, masked-ciphertext correspondence,
sampled precision and runtime claims.
