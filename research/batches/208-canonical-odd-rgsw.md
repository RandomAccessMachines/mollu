# Batch 208 · Canonical odd output restores the clean product

A canonical odd-modulus lookup separates B204's aliased products and returns the correct first weighted product with zero phase error. At Q0, each of B204's CRT fields fails on one unit of gain error in the actual roster. At Q1 the scalar test passes, while the declared two-lane singleton RGSW bank exceeds B168's complete key budget even with tightly bit-packed prime residues. A factored terminal Q0 control using two smaller fields retains a clear arithmetic margin. An encrypted lookup meeting it remains open. [Frozen scope](208-canonical-odd-rgsw-spec.md) · [Exact receipt](../../benchmarks/batch-208-canonical-odd-rgsw.json)

## Product and error envelope

Place `t⁻¹j mod q` in the test vector. A companion-chunk rotation selects that coefficient under the ideal RGSW contract. Each table entry is already a scale-one BGV phase. For gain phase `t⁻¹j+e` and ideal scale-one value phase `t⁻¹D`, ordinary tensoring gives `t⁻¹jD+De mod q`. Multiply by `t` in the decoder and center. With `r=jD+tDe` and `k=RN(r/q)`, the result is `jD−qk mod t`. It is exact precisely when `t` divides `k`. Odd `q` makes the rounding quotient unambiguous. The existing Lean theorem `Mollu.BGVDecode.centered_decode_exact_iff` applies with message `jD`, additive error `De` and `IsCoprime t q`. The replay checks the transparent ciphertext-phase arithmetic separately. [Lean decode theorem](../../Mollu/BGVDecode.lean) · [Pinned tensor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L592-L681)

All four small B204 fields recover the nominal product `65,534·1090=71,432,060` modulo `t` and distinguish `−78,446,592` from `−3,735,552` at both actual prefixes. The recorded error sweep covers 33,792 nominal high/fine products for 33 rows including warmup. The actual extreme difference is `D=−7824`, with high code `j=−41777` at `(259,421)`, head 1, feature 20. Either unit error gives a nonzero carry in the two original CRT fields at Q0.

| Plaintext field | Q0 failures per unit sign | Q1 failures per unit sign | Sufficient Q1 gain-error radius with ideal value | Radius with value error at most one |
| ---: | ---: | ---: | ---: | ---: |
| 786,433 | 0 | 0 | 122,754,064,044 | 1,209,215,401 |
| 13,631,489 | 35 | 0 | 7,081,973,718 | 4,062,474 |
| 14,155,777 | 42 | 0 | 6,819,678,414 | 3,767,203 |
| 2,047,082,497 | 25,886 | 0 | 47,158,747 | 180 |

The radius bounds use `|j|≤65536` and the actual maximum `|D|`. With nonzero value error `e_V`, the error before centering has the extra terms `t·(j e_V+t e e_V)`. These scalar bounds exclude relinearization, an accumulated lookup's error, packing and later operators. Large errors can also be harmless in the modular model. The receipt retains error `80,698,265` at Q0, where one carry equals `t` and the product decodes correctly in each original CRT field.

## Smaller fields and factored release

At Q0, any fully split plaintext field with `t≤q0` that accepts both unit signs on the actual maximum `|D|` must satisfy `t≤5,621,236` even granting `jD=0`. One side wraps for larger `t`, and the resulting nonzero quotient has magnitude at most `7825`, below the smallest fully split `t`. Two such moduli have product at most `31,598,294,167,696`, below twice B204's `67,040,409,050,959` combined F46 capacity. The only B204-aligned prime under the cap is `786,433`. Canonical coefficients permit any fully split `t`. [B204 width and fields](204-aligned-odd-carrier.md)

Three fully split primes `65,537`, `163,841`, `557,057` have product `5,981,481,768,583,169`. Their CRT recovers all 2,112 nominal coarse projected features from the correct field residues. Directly merging high and fine contributions with the unreduced scalar `2^16` inside the Q0 ciphertext instead loses a centered carry on 2,103 features even at zero phase error. That failure concerns this physical merge and does not alter the terminal residue calculation.

Keeping high F30 and fine F46 ciphertext sums separate lets the first two primes suffice, with product `10,737,647,617`. Both factored sums decode and reconstruct on all 2,112 nominal features. A uniform gain error of up to 10 before each of the eight head products fits the exact per-feature no-wrap bounds for these fields with ideal value and mean. This spends two output components per field and leaves CRT centering and recombination to the client. The full Taylor residual and canonical encrypted CKKS continuation remain unpriced.

## RGSW economics

Use the existing 688-coordinate paired input, rank three, degree 512 and 32 companion chunks. The CRT gadget at Q1 uses two centered digits and CRT idempotents for the exact ordered primes `87,961,108,481` and `17,173,774,337`. In the ordinary mask-seeded representation, each of `k+w` rows retains `w` full bodies per digit and per residue limb. A key can serve multiple fields at the same realized source and target secrets, orientation, digit and basis choices. Field-dependent table execution and output handling still need charging. [Common-mask row format](197-shared-mask-cohort.md)

| One bank | Modeled seeded coefficient bytes | NTT polynomial products per timed roster and table |
| --- | ---: | ---: |
| Q0 paired, one full-width digit | 28,180,480 | 70,451,200 |
| Q0 paired, exact base `2^18` | 84,541,440 | 211,353,600 |
| Q0 paired, one digit and auxiliary limb | 56,360,960 | 140,902,400 |
| Q1 paired, singleton CRT | 112,721,920 | 281,804,800 |
| Q1 paired, one full-width digit | 56,360,960 | 140,902,400 |
| Q1 paired, one digit and auxiliary limb | 84,541,440 | 211,353,600 |
| Q1 independent lanes, singleton CRT | 45,023,232 | 360,185,856 |

At Q1, storing each residue in exactly 37 or 34 bits reduces the paired singleton model to 62,525,440 B before headers or seeds. Adding the known 3,933,936 B B178 ingress gives 66,459,376 B, exceeding B168's actual 64,493,158 B by 1,966,218 B. B168's complete median diagnostic CPU is 206.968 ms. The tighter-byte comparison mixes modeled key packing with measured incumbent wire. It excludes more specialized compression, reconstruction work and actual key traffic. [B168 paid comparison](168-shared-weighted.md) · [B178 ingress receipt](../../benchmarks/batch-178-module-sign-raw.json)

A one-digit `g=1` control avoids that bank price but amplifies one body-row error on the actual head-0 transition `0→5767`. At Q0 and `t=65537`, the centered digit is `21,568,503,492`. One unit row error changes the weighted residue from `62,267` to `58,997`. The Q1 replay also fails at `t=13,631,489`. This example is for the full-width update without lowering. If a single digit is independently uniform modulo `q`, a fixed unit error and unit `tD mod q` permute the centered phase. With the other terms fixed, the intended residue has probability at most `ceil(q/t)/q`. This conditional count is separate from any distribution of real RGSW noise or digits.

Duan, Li, Liu and Ma already specify the companion monomial permutation and negacyclic vector lookup in *Large-Plaintext Functional Bootstrapping with Small Keys*. *Meta-PBS* raises input LUT redundancy through staged rotations and packing. Those mechanisms address lookup or address precision. The new screen concerns whether canonical odd output survives a specific paid value multiplication. [BootMMPM §3 and Algorithm 1](https://opencryptology.org/2025/1717/versions/20260428T172000Z.pdf#page=11) · [Meta-PBS §4.1](https://opencryptology.org/2025/2284/versions/20251222T185812Z.pdf#page=11)

The cheapest remaining modeled paired test is Q0 with two small field tables, factored terminal output and a lowering step that can justify the gain-error bound. Prove or measure that primitive in the projected shape before pricing all residual and return costs. The single-lane Q1 price provides a separate higher-work control.

```sh
python3.12 -B -m experiments.canonical_odd_rgsw_screen --verify
```

The exact replay ran on CPython 3.12.12, macOS ARM64. This batch records scalar correspondence, finite model checks and key-size calculations. Native encrypted execution, matched security and full-pipeline timing remain open.
