# Batch 150 character contraction theorem targets

Frozen 2026-12-03 at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f` after the corrected Batch 149 release failure. Fix a field `F`, and define `orbit x₀ i h = x₀ * i ^ h.val` for `h : Fin 4`.

1. `Mollu.CharacterContraction.quarter_turn_orthogonality` takes `x₀ ≠ 0`, `i ^ 2 = -1`, `(4 : F) ≠ 0` and `j k : Fin 4`. It proves `∑ h : Fin 4, orbit x₀ i h ^ j.val / orbit x₀ i h ^ k.val = if j = k then 4 else 0`.
2. `Mollu.CharacterContraction.trace_pairing` uses the same field and orbit hypotheses. For any `a b : Fin 4 → F`, it proves `∑ h : Fin 4, (∑ j : Fin 4, orbit x₀ i h ^ j.val * a j) * ((4 : F)⁻¹ * ∑ k : Fin 4, b k / orbit x₀ i h ^ k.val) = ∑ j : Fin 4, a j * b j`.
3. `Mollu.CharacterContraction.b150_rotation_exponent` takes `h : Fin 4` and proves `(5 : ℕ) ^ (2048 * h.val) % 32768 = (1 + 24576 * h.val) % 32768`.
4. `Mollu.CharacterContraction.b150_slot_orbit` takes `ψ : F` with `ψ ^ 16384 = -1` and an odd natural exponent `e`. It proves `ψ ^ e ≠ 0`, `(ψ ^ (e * 24576)) ^ 2 = -1`, and `ψ ^ (e * 5 ^ (2048 * h.val)) = orbit (ψ ^ e) (ψ ^ (e * 24576)) h` for every `h : Fin 4`.

## Correspondence scope

Within either physical row, a column slot uses an odd exponent of the plaintext root `ψ`. The Galois generator is 5. The four positions at column offsets `0,2048,4096,6144` give the orbit above at each fixed query and feature. Multiplying by `X ^ j` contributes the numerator of the orthogonality kernel. The issuer embeds inverse slot powers and the factor `1/4` into the two weight arrays. An opposite-parity coefficient channel rotated by 128 uses the root value at that shifted base position. The pairing applies to that channel independently. The ring trace over a head orbit is the sum in the theorem. The later row exchange combines the two independent four-head sums.

The theorems concern exact field operations. Encrypted ring phase, Lattigo encoding and rotation conventions, key requirements, modular scaling and rescaling, centered output width, sampling accuracy, and security require separate evidence. The pairing is the usual character orthogonality on a cyclic subgroup. The experiment tests the packed implementation and workload consequences. [Lattigo encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)
