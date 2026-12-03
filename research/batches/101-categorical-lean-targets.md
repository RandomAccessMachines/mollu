# Frozen Lean targets for categorical rounding

Frozen on 2026-12-03 KST at `1b6d2f2` before introducing
`Mollu.CategoricalRounding`. These identities fix the
arithmetic implemented by the public rounding rule. The
separate common-cut argument proves search completeness.
[Common-cut argument and exact replay](101-categorical-rounding.md)

```lean
theorem variance_numerator_flip (sum squares error step : ℤ) :
    5 * (squares + (error + step)^2 - error^2) - (sum + step)^2 -
      (5 * squares - sum^2) = step * (2 * (5 * error - sum) + 4 * step)

theorem normalize_zero_choice {B : Type*} (blocks : Finset B) (body : ℝ)
    (chosen zero : B → ℝ) :
    (body + ∑ i ∈ blocks, zero i) + (∑ i ∈ blocks, (chosen i - zero i)) =
      body + ∑ i ∈ blocks, chosen i

theorem compensated_phase_error {B : Type*} (blocks : Finset B) (body roundedBody : ℝ)
    (original chosen mean : B → ℝ) :
    (roundedBody + ∑ i ∈ blocks, chosen i) -
      (body + ∑ i ∈ blocks, original i) =
        (roundedBody - (body - ∑ i ∈ blocks, mean i)) +
          ∑ i ∈ blocks, (chosen i - original i - mean i)
```

The first statement justifies comparing the score increments
in one word under the program's input and accumulator bounds.
The normalization preserves the selected sum even when the
zero choice has a nonzero lift. In the last statement the
body error is relative to the mean-compensated phase.
Instantiation uses the plus-sign decryption convention. None
of the three identities assumes that a public mask or a
particular secret draw has a specified phase tail.
[Encrypted implementation](../../experiments/quantized/stories_categorical_cubic_test.go)
