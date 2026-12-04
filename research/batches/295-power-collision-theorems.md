# Batch 295 frozen theorem interfaces

Freeze these statements before proof. The arithmetic word
map takes the already encoded integer input. It applies
the observed shift −233017 and the exact first rounded
Chebyshev quotient at scale 16777216 with odd divisor
86867969. The complex output statement grants any
deterministic decoder of that signed stored word.

```lean
namespace Mollu.FirstPowerCollision

def storedPower (word : ℤ) : ℤ :=
  (2 * (word - 233017)^2 - 16777216^2 + 86867969 / 2) / 86867969

theorem stored_power_collision :
    storedPower (-101945) = -3237679 ∧
    storedPower (-101932) = -3237679

theorem first_power_decoder_misses (decode : ℤ → ℂ) :
    (1 / 2000 : ℝ) < ‖decode (storedPower (-101945)) - (Real.sqrt 32 : ℂ)‖ ∨
    (1 / 2000 : ℝ) <
      ‖decode (storedPower (-101932)) - (Real.sqrt (524288 / 16391) : ℂ)‖

end Mollu.FirstPowerCollision
```

The exact manifest and CKKS encoder link the real inputs
to the stated integer words and target expressions.
The Go test compares the two retained arrays at the
declared coefficient and metadata boundary. This theorem
formalizes the decoded-word obstruction and does not model
the encoder or backend.
