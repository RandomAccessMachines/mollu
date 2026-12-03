# Batch 201 · A weighted Taylor return and the one-scalar precision floor

Moving the Taylor derivatives into the coarse lookup would remove multiplication of the returned gain by itself in the wide consumer. The actual guarded heads 0 and 2 cannot fit the three equal-scale functions into one 32,768-cell table with fixed extraction offsets. The blocked precision is earlier than the wide CKKS handoff. The pinned one-digit integer model also cannot supply a sufficiently fine single coarse gain under the separated B196 error allowance. Two high-code coordinates reproduce the clear gain on the same grid. The complete encrypted return remains open. [Frozen screens](201-weighted-return-spec.md) · [Exact receipt](../../benchmarks/batch-201-weighted-return.json)

## Return the Taylor coefficients directly

For `y=g(x₀)`, the three coefficients are `F=(y,1/4−y²,−y(1/4−y²))`. The weighted contribution can be formed as

```text
F₀·V + F₁·(Vδ) + F₂·(Vδ²).
```

This is the same quadratic used in B196. All three returned coordinates enter linearly, while the weights and residual earn their own multiplication, format and scale costs. An ideal carrier at Q0 would still need to meet B168's output scale `2^34`, phase modulus `87961108481`, weighted precision gate and final slot map. [B192 Taylor and value contract](192-smooth-affine-gain.md) · [B168 pipeline](168-shared-weighted.md)

A public head table could give these values at offsets `0,d₁,d₂` without more chunks. The replay rebuilds every guarded address for all 264 gaps including the warmup. Six heads admit three pairwise disjoint translates of their support; all six have a placement in the same extended chunk. Heads 0 and 2 do not admit three disjoint translates. We then permit overlapping entries, both possible negacyclic signs in each relative shift and a separate coefficient tolerance of `ε/(63/512)ʲ` for `Fⱼ`. Each channel receives the full remaining separated allowance `ε` after weighting by its maximum `δʲ`.

Outward integer enclosures of the signed coefficients eliminate all relative offsets except the disjoint ones on those two heads. Heads 0 and 2 retain 1,906 and 116 offsets over the full turn for each of the three channel pairs, respectively. None combine as `d₁,d₂,d₂−d₁`. This is an exact finite obstruction for one equal-scale extract per function. A known multi-value PBS uses a rotated common step vector followed by one clear polynomial product per function. That readout escapes the fixed-offset support restriction, and has its own noise and amplitude costs. [Carpov, Izabachène and Mollimard](https://doi.org/10.1007/978-3-030-12612-4_6) · [Guimarães, Borin and Aranha, Algorithm 5](https://d-nb.info/1228596468/34#page=7)

## The one-digit phase lattice

Let `G=2^46` be the last retained gadget step. In the ideal integer model with zero evaluation-row error, each constituent gadget row has a phase in `G R` for the destination ring `R`. Multiplication by any integer decomposition polynomial and addition stay in that ideal. The pinned extended rotation starts with the public body-rotated table and zero mask. Its initial gadget products, subsequent external products, signed monomial shifts and final addition to the chosen chunk all respect this congruence. Thus the protected update leaves the phase modulo `G` fixed by the public initial rotation. A tiny exact replay deliberately uses arbitrary high and low table bits and nonzero synthetic gadget masks. It checks all 12 updates. The exact model treats the FFT path as the integer linear algebra it implements. Fresh row errors and FFT rounding can perturb the realized low bits. [Pinned extended loop](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de4126d9745ec9d255f656ccb07cf8/tfhe/bootstrap.go#L66-L265) · [B199 native threshold](199-low-code-rotation.md)

Even granting a full `2^64` dyadic gain scale, a single integer-linear phase readout with fixed public body lies on an affine F18 grid. For the step-vector control, `(1−X)·∑Xʲ=2` in the negacyclic ring. All signed shifted sums of a fixed integer readout have the same parity, so the centered readout lives in a coset with spacing at least `2^46` once the input step has amplitude at least `2^45`. This permits arbitrary constant bias in the lattice test.

Sixteen actual head-0 guarded cells give an outward upper bound of `0.063218` for their largest circular residue gap modulo one F18 unit. To fit an arbitrary bias within the remaining B196 allowance of `1.70183445e-6`, their largest gap would need to be at least `0.10774862` units. The receipt binds the exact rational comparison. This rejects the single centered scalar at any common dyadic scale up to `2^64` for the frozen separated budget. It leaves joint numerical compensation, extra coordinates, different gadget profiles and non-dyadic decoders open. The guarded cells are clear admissible LUT inputs. The phase-lattice check is conditional on the integer zero-row-error model and a fixed public body and readout. It does not assign a failure rate to actual encrypted inputs. [B196 precision scope](196-shared-stochastic-mask.md) · [Verified B199 diagnostic](../reviews/batch-199-independent.md)

## Stronger modeled schedules and the remaining gap

The counts below cover the timed roster and keep the width-two rank-three bank at one digit, base ring degree 512, and 32 extended chunks per lookup. Three or four full passes reuse the bank. The stronger partial pass pairs heads that differ by the second head bit. The actual labels have difference 3 in that case, and 32 of the 128 pairs contain heads 0 and 2. Only these pairs need a second clear table for the third derivative. That changes the common secret template to `{0,3}` and uses 690 input coordinates. [B197 same-bank accounting](197-shared-mask-cohort.md)

| Table layout | Seeded bank model | Extended products | Dense polynomial products |
| --- | ---: | ---: | ---: |
| One overlay, rejected above | 28,180,480 B | 2,818,048 | 70,451,200 |
| Mixed 128 plus 32 passes | 28,262,400 B | 3,532,800 | 88,320,000 |
| Three complete passes | 28,180,480 B | 8,454,144 | 211,353,600 |
| Fourfold stride for three tables | 28,180,480 B | 11,272,192 | 281,804,800 |

These are models of arithmetic and body-seeded storage. B168's complete measured budget is 64,493,158 B and 206.968 ms diagnostic CPU. Keeping B192's other costs leaves 46,141,302 B before the CM bank and all return. The adjacent-pair one-digit bank leaves 17,174,390 B after three hypothetical whole-polynomial Q0 rows at 262,144 B each, or 15,601,526 B after nine rows. These are row stresses, with no coefficient extraction, scale conversion or slot repacking credited. The one extra gadget digit at the pinned base already costs 56,360,960 B for the adjacent-pair bank alone, exceeding its bank-and-return allowance by 10,219,658 B. The mixed calculation separates geometric feasibility, precision and the missing actual converter.

## Exact two-coordinate escape

Use two signed codes at raw amplitude `2^63`, both multiples of `G`. Encode the high part `u/2^17` and the centered fine part `v/2^33`. Each head's fixed table supplies the two values at distinct guarded shifts, with the fine offset divisible by 32. The common extraction index fails for the adjacent heads 2 and 3. They still use chunk zero with distinct in-chunk fine indices 175 and 135. The replay constructs and reads all 19,315 per-head occupied addresses, and the reconstructed clear gain error is at most `67107060/2^60`, less than `5.821e-11`. The hashes bind the exact signed tables. This is a clear two-coordinate gain representation. An actual return must preserve both phases and align the fine factor `2^-16` in the destination carrier. Halving a ciphertext component or relabeling its scale alone does not provide that addition under the same metadata. The other two Taylor coefficients and the encrypted residual products remain additional costs.

The next discriminator is a paid two-coordinate gain readout at two guarded head-0 phases under one realized short key, followed by the first scale-aligned wide weighted addition. Charge both coefficient extractions and the actual output-key material. The frozen residue-circle gate still rules out using a single ordinary ideal phase as the replacement. [Multi-value blind-rotation alternatives in MOSFHET](https://doi.org/10.1007/s13389-024-00359-z)

```sh
python3.12 -B -m experiments.taylor_weighted_return_screen --verify
```

The exact replay ran under CPython 3.12.12 on macOS ARM64. This batch contains no encrypted rotation, backend refinement, throughput measurement or security equivalence result.
