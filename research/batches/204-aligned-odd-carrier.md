# Batch 204 · Reject decode-only odd alignment as a value carrier

Odd alignment recovers the B201 gain indices in the ideal coefficient decoder. Both stock multiplication conventions fail on an actual F13 difference before packing or CKKS conversion. Multiple aligned plaintext fields retain the same ordinary-product alias in the tested regime. This closes the direct weighted carrier and leaves protected phase recentering as a separate operation. [Frozen scope](204-aligned-odd-carrier-spec.md) · [Exact replay](../../benchmarks/batch-204-aligned-odd-carrier.json)

## What the decoder preserves

Write `S=2^18`, `t=mS+1` and the torus phase `j/S`. Rounding to BFV gives `mj`, with code margin `1/2−|j|/S`. The two B201 coordinates have `|j|≤65,536` and `|j|≤32,768`, hence margins of at least `1/4` and `3/8`. For a target ciphertext modulus `q`, `center_q(tφ) mod t` is `−q` times the nearest BFV code. The pinned BGV coefficient decoder therefore reads `j` at scale `−qm mod t`. The tag changes interpretation. It leaves the actual phase near `qj/S`. Applying the integer inverse `m⁻¹=−S mod t` physically instead takes the ideal torus signal to `−j`, zero modulo one. [Pinned coefficient codec](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L391-L493) · [BFV on the torus, CHIMERA §3](https://eprint.iacr.org/2018/758)

The calibrated ingress stress uses the maximum raw error `509,069,056` from eight archived B199 high sign controls. It budgets up to `t·1537/(2q)` code units for rounding the body and three 512-coefficient binary mask columns. This is a conditional sizing rule before return-key error. Measured sign residuals supply no bound on the arbitrary gain table. [B199 native controls](199-low-code-rotation.md)

Keeping the weighted high and fine numerators separate needs signed capacities of `1,022,956,373` at F30 and `596,248,767` at F46. Combining them at F46 needs `67,040,409,050,959`. These magnitudes are maxima of independent per-head intervals from the actual guard. They include the original F13 values and place the mean in the high contribution.

| Clear carrier mode | Plaintext modulus or moduli | Calibrated ingress | Pinned size gate |
| --- | ---: | --- | --- |
| Smallest aligned prime | 786,433 | Q0 | Fits |
| Two centered weighted numerators | 2,047,082,497 | Q1 | Fits |
| One common F46 numerator | 134,080,821,723,137 | Fails both Q0 and Q1 | Exceeds `Q[0]` |
| Common F46 numerator via terminal CRT | 13,631,489 and 14,155,777 | Q0 in each field | Both fit |

The large one-field algebra control recovers only two of the eight archived high codes. Independently, Lattigo v6.2.0 requires `t≤Q[0]`, which here is `87,961,108,481`, even when the ciphertext uses Q1. The small pair's CRT product is `192,964,318,461,953`. Reconstructing the integer after decryption would meet the clear centering requirement. That operation does not return an encrypted CKKS tensor, and a finite-field slot encoder and a CKKS slot encoder require different transforms. [Pinned BGV parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go#L79-L130) · [Encrypted sample packing](https://eprint.iacr.org/2020/015)

## The first value product loses the carry

Let `φ=RN(qj/S)` be the transparent phase after modulus switching and `r=center_q(tφ)`. A native scale-one positive F13 integer `D` has `t·phase ≡ D (mod q)`. The standard tensor operation multiplies the phases by `t` and multiplies the metadata scales. Its output at scale `−qm` is therefore

```text
(center_q(r·D) mod t)/(−q m) = jD − S·k   (mod t),
k = RN(r·D/q).
```

`Mollu.AlignedTorus.tagged_product_carry` proves the residue identity from `t=mS+1`, the unit tag and the integer representatives. Its assumptions include the ingress quotient `m*j` and the adjusted product numerator. It does not select the native centering quotients. For the four admitted small fields at Q1, plain modulus-switch rounding shifts `r·D/q` from `jD/S` by at most `8008186728264/1510624227485070852097` under the actual `|D|≤7824` bound and the tested positive lift. This is less than `1/S`. Away from centered midpoints, `k=RN(jD/S)` for this ideal scalar model, so the ordinary output retains only the centered product modulo `S` for these fields. [Theorem scope](204-aligned-odd-carry-theorem.md) · [Lean](../../Mollu/AlignedTorus.lean) · [Pinned standard tensor and scale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L592-L681)

For token pair `(259,421)`, head 0, feature 0, take the nominal coarse cell 5767 and `j=65,534`, `D=1090`. The intended product is `71,432,060`. The ordinary tensor gives `128,892` in every admitted small field, with carry 272. The complementary-scale BFV-style product, which encodes the value at `−q/m mod t` to earn final scale `−q`, also fails in each field. For `t=2,047,082,497` it gives zero. The replay computes the centered wide product and divide-then-multiply convention used by that tensor variant. Both failures occur on transparent scalar inputs before any gadget error or mask conversion. [Pinned scale-invariant quantization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L978-L989) · [Pinned basis centering and lowering](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L176-L191)

At the same public head 2 and feature 11, `[308,228]` and `[382,86]` give products `−78,446,592` and `−3,735,552` at admitted coarse cells. Both have centered remainder `−65,536` modulo `S`. All four ordinary field outputs coincide. The single head's weighted contribution differs by `285/4096`. This rules out reconstructing that product by CRT from these direct tensor outputs. It leaves a cleaner phase representation, additional product information and other arithmetic paths open.

## Correction and paid comparison

Using only the high gain coordinate in the derivative coefficients adds less than `5.0e-7` to the clear gain bound before the residual's rounding. Carrying that expression exactly as a centered integer instead of requantizing leaves separate F76 and F122 numerators. The archived guarded test with token pair `(14,294)` and feature 20 needs reduced numerator magnitudes `1,188,687,481,809,699,602,705` and `845,955,695,941,181,701,965,699,480,223,041`. The B199 stress gives `t≤9,059,057,831` before receiver rounding at the high end of the gain. Even allowing its square for two fields, capacity is below twice each witness. This is a width failure for those exact centered numerators, conditional on that calibration.

The optimistic seeded model puts the Q1 factored ingress, paired coarse bank, three switching terms, one relin and three head keys at 37,619,440 B before packing. The two CRT fields at Q0 admit a shared-key lower accounting of 33,949,424 B if the actual secret, Q/P bases, orientation and representations agree. Each field still incurs its own value encoding and arithmetic. B168 measured 64,493,158 B for the complete key wire and a diagnostic CPU median of 206.968 ms. The model's front end has 2,818,048 extended coarse products before the missing receiver work. The exact tensor failure prevents a full matched comparison. [B197 seeded and work model](197-shared-mask-cohort.md) · [B168 complete control](168-shared-weighted.md)

A future receiver needs a paid phase recentering that removes the deterministic `j/S` offset from the BFV code before the first encrypted value product. Its smallest decisive test is the nominal token witness under a source phase with a nonzero hidden wrap. The output should reach the correct tensor product at the actual field and declared scale.

```sh
python3.12 -B -m experiments.aligned_odd_carrier_screen --verify
```

The replay used CPython 3.12.12 on macOS ARM64. This is an exact scalar and guarded-width study. It supplies no native packed correctness, timing, security equivalence or formal backend refinement.
