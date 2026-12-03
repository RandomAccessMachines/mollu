# Batch 197 · Reject the 28-lane shared-mask coarse bank

The first actual B195 cohort exceeds the complete B168 key budget before any return. A reusable two-lane template on the B196 masks clears the bank price and has an exact three-source interleaving. The 256-lane CKKS slot return remains the decision gate. [Frozen screen and review amendment](197-shared-mask-cohort-spec.md) · [Exact receipt](../../benchmarks/batch-197-shared-mask-cohort.json)

## Phase and bank of the actual cohort

For the 28 positions from 0 through 336, the common mask covers 1,023 coordinates on the unwrapped interval \([-686,336]\). Write its words as \(\tilde a_u=(-1)^{\lfloor u/1024\rfloor}a_{u\bmod1024}\). The phase at position \(p\) is the adjusted body plus \(\sum_u\tilde a_u s_{p-u}\), with zero outside the 687 source positions. The wrap sign can live in the common public words. Each lane still requires its own shifted binary key column. A unit mask and unit secret give contributions 1 and 0 at positions 0 and 3. A unit at mask index 1,020 and a unit at secret index 4 give a contribution of −1 at position zero. The shifts change coefficient indices rather than acting by ring Galois automorphisms. Under the paper's minus phase, negate the common mask or use the opposite rotation convention. [Sharing the Mask, Algorithm 6 and Appendix B.3](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=41)

B168 supplies a measured complete wire budget of 64,493,158 B and a diagnostic median packet CPU time of 206.968 ms. Replacing the ordinary 45,023,272 B B178 BRK in the B192 model leaves a non-BRK subtotal of 18,351,856 B. The resulting coarse-bank and return allowance is 46,141,302 B. The old BRK, hypothetical new storage and B168 measured wire costs remain separately identifiable. [B168 samples](../../benchmarks/batch-168-shared-weighted-comparison-raw.json) · [B178 key records](../../benchmarks/batch-178-module-sign-raw.json) · [B192 model](../../benchmarks/batch-192-smooth-affine-gain.json)

For one gadget digit, Table 7 prints `n(k+w)N` seeded words. Equation (1) supplies `k+w` CM-GLev ciphertexts with `w` bodies each. Keeping these bodies and seeding only the common masks gives `nw(k+w)N` words. The replay includes both counts and the allowance for dropping diagonal rows for public-zero source padding. The smaller printed figure is a favorable compression grant. [Sharing the Mask, Equation (1) and Table 7](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=11)

| One 28-lane bank | Table 7 grant | Ordinary mask-seeded bodies |
| --- | ---: | ---: |
| Direct 16,384-degree table | 4,156,686,336 B | 116,387,217,408 B |
| Optimistic degree 512 with 32 chunks | 129,896,448 B | 3,637,100,544 B |
| Extended, grant deletion of known-zero diagonal rows | | 2,558,115,840 B |

Even granting a rank-zero destination and only 687 common coordinates, the smaller printed price is 78,790,656 B. The paper's Appendix C.1.1 on-demand construction instead needs packing and functional-switch keys and assumes `n<N`; here that assumption fails at degree 512. This closes the direct bank with the frozen cohort and the granted extension. [Sharing the Mask, Appendix C](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=42)

The extension has a clear ring identity. In the basis `1,Y,…,Y³¹` with `X=Y³²`, a common public rotation permutes the chunks and applies signed in-chunk monomials. The CMUX applies the same binary column to every chunk for its lane. A tiny exact replay matches the full negacyclic rotation across all coefficients for three lanes with distinct bodies and addresses. In the dense per-coordinate product model for the 28 actual lanes, the shared mask cuts polynomial decompositions from 2,462,208 to 1,014,816, while polynomial products increase from 9,848,832 to 31,459,296. Those counts assume the same 32 chunks and one mask step per coordinate in both paths. The pinned 256-lane independent loop separately counts 5,578,752 interior external products after excluding startup. These are arithmetic counts. [Extended TFHE](https://eprint.iacr.org/2023/402) · [B195 contract](195-block-dither.md)

## Two-lane bank after stochastic rounding

B196's clear conditional screen passes the 32,768-cell contract with the three original masks and leaves about `1.70e-6` of gain margin before protected arithmetic. The retained 112, 112 and 32 positions partition into translated templates from the low ternary digits. For a translation by `t`, take the signed view at `t+u` so the same key columns serve every view. This uses the same original and destination key identities for all views. The phase replay checks every retained position at each template width. A direct width-112 bank still needs at least 482,344,960 B under the smaller optimistic printed count. [B196 result](196-shared-stochastic-mask.md)

| Lanes | Views | Coordinates | Mask-seeded bytes | Polynomial product ratio to same-shape serial |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 256 | 687 | 11,255,808 | 1 |
| 2 | 128 | 688 | 28,180,480 | 0.7824 |
| 4 | 64 | 691 | 79,249,408 | 0.7701 |
| 8 | 32 | 700 | 252,313,600 | 0.9634 |
| 16 | 16 | 727 | 905,248,768 | 1.4923 |

The two-lane `[0,1]` template is the strongest retained genuinely batched bank in this catalog. Its nominal counts are 2,818,048 external products and 70,451,200 polynomial products across 256 gains. The same-format seeded single-lane control uses 11,255,808 B and 90,046,464 polynomial products. Neither modeled seed bank has been loaded or measured. The 128 calls are timed-roster geometry and use the same material for an additional warmup. Seeding also leaves reconstruction, live memory and transform preparation to measure. The shifted source columns are correlated and the target GLWE matrix adds another key family. Their full joint transcript and any estimator comparison remain open.

## Exact return geometry and missing steps

For two lane phases with shared rank-three mask, use the degree-1,024 ring with `Z²=X`. Interleave the bodies and each target-secret column pair,

```text
B*(Z) = B₀(Z²) + Z B₁(Z²)
Sᵢ*(Z) = Sᵢ,₀(Z²) + Z Sᵢ,₁(Z²)
Aᵢ*(Z) = Aᵢ(Z²)
```

Then `B* − ∑Aᵢ*Sᵢ*` is the interleaving of the two original phases. This applies to the chosen coefficient-zero chunk of the logical rotation and embeds into degree 16,384 by `Z→X¹⁶`. The exact replay checks the entire small interleaved phase and its larger embedding, including the unwanted coefficients. Simply shifting and adding a second pair mixes an unwanted coefficient into the second pair's destination. The example gives −5 there instead of 4.

The two-lane bank leaves 17,960,822 B before return. In B192's coefficient model, three Q4 rows at 3,932,160 B each leave 6,164,342 B. Pricing six separate column/mask relations instead misses by 5,632,138 B. One source term can use one hypothetical modeled row only where the destination switch supports that whole-polynomial digit; neither row count gives a paid scheme converter. Torus coefficient scaling to Q4 must also reach the CKKS scale. A componentwise modulus switch from a 64-bit torus has output quantum `Q4/2^64`, so all gains of magnitude at most `1/2` would round to zero at CKKS scale `Δ` when `Q4 > 2^64 Δ`. After a compatible conversion, the selected coefficients from all 128 pairs still need isolation, packing into the declared wide slots and value broadcast. The receiving B192 circuit consumes the coarse gain at Q4 and the residual at Q2 before the final weighted projection. Those conversion, precision and work costs remain open. [B192 level and value contract](192-smooth-affine-gain.md)

The decisive next check for this geometry is an executable two-pair return with correct scale and slots, including every required key. Expand only if the fixed converter retains the roughly 1.70e-6 gain margin, can be reused over the 128 pairs within the 6,164,342 B remaining allowance and has a plausible full-cut work budget. The published extraction and CMUX, coefficient interleaving and exact accounting support a restricted deployment decision.

Run the exact replay on CPython 3.12.12, macOS ARM64. It binds the relevant source and artifact hashes. The B196 reuse condition was checked against `f9ea97e` and receipt SHA-256 `d47185e088730164a19b7e94b5c6681bfab6d5c07df0370dfe4f37c09e85941a`. This batch ran a clear integer oracle and contains no encrypted native run.

```sh
python3.12 -B experiments/shared_mask_cohort_screen.py --verify
```
