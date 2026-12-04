# B334 · One constant coefficient decides the sampled final phase

Lean checks the two steps used by the final-only discriminator. When every signed coefficient automorphism fixes the constant reading, the actual sequential update `x ← x+σ(x)` doubles that reading at each step. For the six feature shifts the folded constant is 64 times the original constant, regardless of the remaining coefficients. The proof states the invariance of the reading explicitly. In the B334 oracle the automorphisms multiply the monomial index by an odd unit modulo `2N`, so only the original constant can contribute to coefficient zero. [Frozen proof interface](334-final-projection-proof-spec.md) · [Lean source](../../experiments/ReferenceFeatureFoldConstant.lean) · [Final-phase oracle](334-final-projection.md)

The exact t-scaled remainder uses the centered residue of `x*Tinv` modulo the dropped prime `d`. Changing the high lift by `q*d*k` leaves that residue identical. Given the two exact integer quotients, the lowered lift changes by `q*k`, so its residue modulo the retained `q` is identical. A wrapped example checks a high lift of 2710, dropping 17 at `T=13` and retained modulus 97. Centering the high lift shifts the quotient from 164 to −30. Both give the same final residue. The quotient equations and the backend's chosen representatives are assumptions of the Lean interface. The exact Python check supplies those equations, the fixed field's modular tags, retained coefficients and slot comparison. Neither result bounds noisy key switches or verifies Go execution.

`read_fold` uses `propext`. `lower_modEq` uses `propext` and `Quot.sound`. The standalone proof passed with Lean 4.29.1 on macOS ARM64 under the cooperative proof lease `6a697a34-da7a-41c4-9764-5aeb47f413f0`.

```sh
source tools/lean-env.sh
lake env lean experiments/ReferenceFeatureFoldConstant.lean
```
