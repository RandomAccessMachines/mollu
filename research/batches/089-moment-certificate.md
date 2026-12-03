# Frozen Batch 089 output-observable polynomial certificate

Frozen on 2026-12-03 KST after constructing the rational witness
and before Lean implementation. Let each row be one observed output
coordinate from a public token pair. A column is the weighted sum
across attention heads of one fixed score-gap monomial. The same
polynomial coefficients apply at every head. Here the matrix entry
`moment i j` includes the actual signed value contraction and W_O
weight for the row and degree. A finite witness annihilates the
columns of that observable moment matrix.
[Finite experiment and numerical enclosure](089-two-token-logit-lookup.md)

```lean
theorem certificate_bound {I J : Type*} (samples : Finset I) (columns : Finset J)
    (weight target : I → ℝ) (moment : I → J → ℝ) (coeff : J → ℝ) (budget : ℝ)
    (annihilates : ∀ j ∈ columns, ∑ i ∈ samples, weight i * moment i j = 0)
    (uniform : ∀ i ∈ samples, |target i - ∑ j ∈ columns, coeff j * moment i j| ≤ budget) :
    |∑ i ∈ samples, weight i * target i| ≤ (∑ i ∈ samples, |weight i|) * budget

theorem refutes_uniform_bound {I J : Type*} (samples : Finset I) (columns : Finset J)
    (weight target : I → ℝ) (moment : I → J → ℝ) (coeff : J → ℝ) (budget : ℝ)
    (annihilates : ∀ j ∈ columns, ∑ i ∈ samples, weight i * moment i j = 0)
    (separates : (∑ i ∈ samples, |weight i|) * budget < |∑ i ∈ samples, weight i * target i|) :
    ∃ i ∈ samples, budget < |target i - ∑ j ∈ columns, coeff j * moment i j|
```

The algebra uses real finite sums. The application supplies
annihilation using exact rational coefficients. The nonzero weighted
target comes from the recorded outward sigmoid enclosure at its
specified dyadic inputs. Lean certifies the separating implication.
The Python experiment reconstructs the actual witness and its safe
gap to the `5e-4` budget. Per-head coefficients, changed weights,
different token domains, and encrypted numerical errors have separate
scope.
