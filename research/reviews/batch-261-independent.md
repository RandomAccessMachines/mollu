# Independent review of Batch 261

The five-witness obstruction matches the frozen statement at `aeef8ea`. Corrected author revision `a5b3bde` retains the Lean theorem and instantiates the executable witness at both priced ciphertext limbs of B260's split case. The result rules out an exact fixed affine recombination of the ambient secret and its square for the projected square. [Frozen statement](../batches/261-projected-square-obstruction-spec.md) · [Lean module](../../Mollu/ModuleSquareProjection.lean)

## Algebra and specialization

At `s=0` the universal identity forces the constant `c=0`. Adding the equations for `s` and `−s` cancels the linear term in `s`. Their ambient squares coincide, so cancellation of `2` gives `b(s²)=π(s)²`. The unit pair then forces `b(1)=1`. The `x` pair forces `b(x²)=0`, while `x²=z·1` and linearity over `S` give `b(x²)=z b(1)=z`. The theorem uses the stated nonzero hypotheses on `2` and `z`. For example, in `F₂[Y]/(Y²−1)` the constant coefficient map can serve as the first linear term because squaring fixes each scalar in `F₂`. With `z=0`, the constant projection from `S[Y]/(Y²)` is multiplicative and can itself serve as `b`.

B260 uses `Z=X²⁵⁶`, `Z⁶⁴=−1` and the strand-zero projection. The relative generator called `Y` in the B261 specification is this full-ring indeterminate `X`. The five actual ambient test polynomials are `0,1,−1,X¹²⁸,−X¹²⁸`. Squaring the second pair yields `X²⁵⁶` with positive sign. Specialize the coefficient ring `Z_Q[Z]/(Z⁶⁴+1)` through a ciphertext limb `F_p` and send `Z` to a root `z` with `z⁶⁴=−1`. The relative fiber is `F_p[X]/(X²⁵⁶−z)` and the projection remains its constant-coordinate map. Any proposed linear maps over the original coefficient ring descend to the fiber because their linearity sends the specialization kernel times the ambient module into the kernel in their codomain. Consequently a universal affine identity in B260's ring would survive specialization and contradict the field theorem. [B260 module and sign convention](../batches/260-coefficient-projection.md)

The first source draft's rank-256 plaintext-field row illustrated the ring shape. The corrected executable uses the actual `q0` and `d` for the `t=14,155,777` split profile. I independently checked both fields for primality, verified `z⁶⁴=−1` and squared the five ambient monomials before specialization. In each rank-256 case the specialized ambient-square sequence is `(0,1,1,z,z)` and the projected-square sequence is `(0,1,1,0,0)`. The same checks work on the single field configuration's ciphertext limbs.

| Ciphertext limb `p` | Exact order-128 `z` |
| ---: | ---: |
| 16,580,609 | 3,486,001 |
| 549,755,486,209 | 474,974,848,482 |
| 1,125,899,904,679,937 | 655,372,820,765,122 |
| 2,305,843,009,211,662,337 | 1,958,553,538,204,635,930 |

## Scope and replay

The conclusion concerns a fixed rule under the same public coefficients and exact agreement on every ambient secret. It also rules out agreement on any domain containing the five witnesses. A fixed-weight support may omit those inputs. Nonlinear evaluation, coefficient maps that are linear only over a smaller base, independently supplied quadratic terms, additional switching keys and approximate correctness remain outside this obstruction. Reuse of B260's linear projected phase and its linear consumers remains valid. The theorem supplies no security or cost claim about alternative conversions.

I checked the actual Lean source with the canonical pinned Mathlib build and Lean 4.29.1. `#print axioms` returned `propext`, `Classical.choice` and `Quot.sound`, all on the permitted list. The corrected Python entry point passed its toy field and both priced split limbs. The standalone tests are local kernel and exact-integer checks. [Witness source](../../experiments/projected_square_obstruction.py)

```sh
source tools/lean-env.sh
lake env lean Mollu/ModuleSquareProjection.lean
python3.12 -B -m experiments.projected_square_obstruction
```
