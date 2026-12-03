# Batch 211 · Center the field tables and keep the transport gate

The unreduced B208 factored carrier loses its Q0 margin when the gain, value and mean all carry unit errors. A two-field module layout with centered table codes restores the scalar margin over the full guarded roster. The last auxiliary lowering still lacks the required error guarantee. Fusing the value into one fixed linear blind-rotation state would also require a larger state for the exact code chart. [Frozen screens](211-factored-noise-maps-spec.md) · [Exact receipt](../../benchmarks/batch-211-factored-noise-maps.json)

## A clear two-field survivor with simultaneous errors

For scale-one canonical gain and value phases `j/t+e_G` and `D/t+e_D` in the ciphertext residue ring, ordinary BGV tensoring multiplies the phase by `t`. After adding the mean and folding the eight heads, the integer argument to the centered decoder is

```text
Σ (j D + M) + t · Σ (D e_G + j e_D + t e_G e_D + e_M).
```

Here `/t` is the modular inverse. The separate F30 high and F46 fine numerators use the original F13 value differences. Only the high numerator has the mean. The issuer can encrypt that mean at its literal F30 weight instead of amplifying its error by `2^16` online. The two encrypted value inputs still encode an invertible transform of the two original F13 values over each odd field. [Canonical product and wrap theorem](208-canonical-odd-rgsw.md) · [B168 encrypted value boundary](168-shared-weighted.md)

The replay evaluates the simultaneous error box `|e_G|,|e_D|,|e_M|≤1`, with no mean term in the fine component. At each allowable fixed code the extrema are at the error corners, since the expression is affine in each variable separately. For each head and channel the joint extrema over the coarse guard occur at the guarded minimum or maximum physical code. This is an exact box calculation in scalar coefficient units. It leaves the distribution of realized packed ciphertext errors open.

With unreduced codes, B208's two original fields `65,537` and `163,841` need odd ciphertext moduli of at least `135,040,839,555` and `593,722,781,571` for the nominal box. The actual `Q0=87,961,108,481` fails on 1,602 high and 790 fine nominal inputs in the smaller field, and on all 2,112 in each channel of the larger field. In the smaller-prime `p≡1 mod1024` catalog, the two largest guarded survivors with unreduced codes have product `1,635,859,457`, below twice the required factored magnitude `1,022,956,373`.

Putting `center_p(j)` in each canonical test vector preserves the plaintext residue and reduces the physical coefficient that multiplies the value error. The smallest-maximal-prime pair in the frozen centered catalog is `40,961` and `50,177`. Their product `2,055,300,097` covers both factored numerators. These are the guarded intervals in the actual Q0 integer decoder domain.

| Field | F30 high phase interval | F46 fine phase interval |
| ---: | ---: | ---: |
| 40,961 | [−20,015,086,730, 20,066,866,962] | [−21,011,521,389, 21,023,363,609] |
| 50,177 | [−27,745,898,625, 27,730,624,371] | [−31,299,328,925, 31,317,730,175] |

At `p=50,177`, increasing only the gain-error radius to two produces a nominal wrapped corner at `(259,421)`, feature 0. The high phase reaches `−44,893,396,268`, beyond the negative Q0 midpoint. The decoded residue is `40,458` instead of `15,809`. This is a counterexample for the specified error box. It is a separate question whether an actual encrypted execution realizes its combination of head errors.

## Two public maps in a smaller plaintext module

Use `Y=X^32` at the same physical degree 16,384. For both primes, the degree-512 subring has 512 base-field roots of `Y^512+1`. At each root `ξ`, the ambient component is the rank-32 algebra with `X^32=ξ`. A subring scalar `G(Y)` thus multiplies 32 feature coordinates in each component without a per-feature broadcast. Put the two 32-feature halves in the two `±5^i` rows of Y roots, and use `i=query+32·head`. The public basis at lane `i` is `X^(5^(−i) f)`, with exponent computed modulo 32,768. A rotation by `5^s` sends the input lane `i+s` and its basis to the output lane `i` so long as that row index does not wrap. The head-zero sum uses only such contributions.

The exact layout checks 34,816 nonwrapping feature transports in each field. A bare `X^1` basis at offset 32 acquires the factor `Y^892`. At a 256-lane wrap the twisted basis also acquires a factor, `Y^992`. The valid map is for the released head-zero positions. The first map interpolates the selected gain values at the Y roots and duplicates them across the two rows. Its direct interpolation array has 130,816 nonzero entries out of 131,072 for each field. The inverse readout evaluates each component polynomial at Y roots, then inverts the public feature permutation and monomial factor. These are public algebraic maps. Realizing them under encryption still requires a compatible short-to-wide key and actual extraction, transform, packing and output conventions. No costed CKKS conversion follows from the field representation. [FIMD extension packing](https://eprint.iacr.org/2022/771) · [Related B173 representation](173-guarded-coordinates.md) · [Encrypted sample packing](https://eprint.iacr.org/2020/015)

## The encrypted lowering gate

Take the actual B168 auxiliary prime `P`, four binary taps `s=1+Y+Y²+Y³`, mask `A₁=(P−1)s/2`, and body `A₀=−A₁s`. The pre-lowering phase is identically zero. Each mask coefficient lowers to zero. At coefficient three the body has value `−2P+2` and centered remainder 2, so the lowered phase there is −2. This exact integer witness prevents obtaining a uniform unit gain-error guarantee from the assumption of zero accumulator phase error alone. It gives no failure frequency for the actual RGSW masks.

The modeled paired Q0 one-digit auxiliary bank uses 56,360,960 B. With known B178 ingress charged it leaves 4,198,262 B against B168's complete 64,493,158 B key wire. Charging three hypothetical Q0 source rows, one relin and three head rows of 262,144 B each leaves 2,363,254 B for both actual maps, residual and release. That arithmetic is a budget scenario. Actual prefix and basis compatibility, seed regeneration and key traffic still need evidence. B168's 206.968 ms diagnostic CPU median is the control. There are no new timed measurements. [B208 key model](208-canonical-odd-rgsw.md) · [B168 paid pipeline](168-shared-weighted.md)

## One shifted encrypted-value state is insufficient

Let `E` be a fixed linear encoder of an arbitrary 64-coordinate encrypted value difference into one shift state, and `L` a fixed linear readout of its exact weighted result. With `R` the common monomial shift, the proposed fused lookup at the guarded addresses requires `L R^a E=G(a)I`. Here `G=2^16 j_H+j_F` is the combined fixed-point chart and the mean is separate. This also follows for a single state with two readouts by combining those readouts linearly.

On addresses `a=u+v`, stack the block rows `L R^u` and the block columns `R^v E`. Their product is `H_G⊗I_64`. Its rank is `64 rank(H_G)`, which is bounded by the dimension of the state between the blocks. The head-zero guarded interval contains `[-289,223]`. Its exact 257-by-257 Hankel has nonzero determinant in each of the two original and two new fields. The fixed linear state needs dimension at least 16,448. The next dyadic negacyclic degree is 32,768, twice the original logical half-table degree in the same companion schedule. This rejects this way of dispensing with the two maps at the old size. It leaves approximate readouts, non-shift state updates and model-specific correlated value inputs open. [BootMMPM companion geometry](https://opencryptology.org/2025/1717/versions/20260428T172000Z.pdf#page=11) · [Meta-PBS address-side redundancy](https://opencryptology.org/2025/2284/versions/20251222T185812Z.pdf#page=11)

The next discriminator is delayed **final** lowering through the value product and head fold in the compatible `QP` basis. A gain phase `P·t⁻¹j+η_G` times a native `QP` value phase `t⁻¹D+η_D` gives `P·(t⁻¹jD+jη_D)+(D+tη_D)η_G` after BGV tensoring. Scale the mean by `P` too, then test one degree-two lowering of the sum with its actual centered remainders, including the coefficient of the quadratic secret term. Price relinearization and any separate auxiliary basis. This puts last-stage rounding after weighting. It still owes earlier blind-rotation lowering errors, QP value issuance, actual coefficient maps and the extra key rows. A change of `qk` from lifting the value phase from Q adds the cross term `t·η_G·qk`. First run the explicit unit and two-unit guard witnesses with the paid QP stages.

```sh
python3.12 -B -m experiments.factored_noise_maps_screen --verify
```

The exact runs used the CPU allocator's ordinary experiment slots and CPython 3.12.12 on macOS ARM64. This batch establishes a clear scalar/error envelope and a restricted exact rank result. Native lowering, uniform packed precision, security equivalence and the full protected comparison remain open.
