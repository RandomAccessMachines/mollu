# Batch 250 · Fully split BGV has field capacity and misses the prepared two-state wire target

Eight of 25 fixed quantizers pass both the residual and energy gates on the entire prepared Stories260K cohort. The one-field schedule ties B249's native byte geometry at the matched state levels. Two fields increase recurrent bytes even with one shared evaluation bank. Tight frames and a very small auxiliary prime can lower projected first-use bytes, but the matched recurrent transaction remains larger. The cheapest early-drop shapes also give wrong energy residues on canonical clean low phases. Keep B249 for the tested prepared encrypted residual and RMS energy boundary. [Frozen protocol](250-split-rms-energy-spec.md) · [Exact receipt](../../benchmarks/batch-250-split-rms-energy.json) · [B249 native results](249-ckks-rms-energy.md)

## Exact capacity and layout

The selected F10 gain and F12 difference codes produce residual numerators at F22 and squared-energy numerators at F44. Maximum absolute residual errors are `4.059014e-4` against the exact prepared reference and `4.763996e-4` against the original model. The corresponding normalized energy errors are `2.548069e-4` and `3.248253e-4`. All 32 normalized energies remain in `(-1,1)`. The original `5e-4` gates apply to both references. Use the signed terminal energy numerator `E=Σ_f R_f²−9·2^44`, with the public affine unit and exact epsilon at final decoding. The evaluator folds every feature without trusted intermediate arithmetic. The two final states have independent signed CRT readouts.

| Integer quantity or condition | Minimum-width passing case |
| --- | ---: |
| Maximum absolute partial numerator | 1,489,784 |
| Maximum absolute residual numerator | 5,347,698 |
| Maximum individual square numerator | 28,597,873,899,204 |
| Maximum absolute centered energy numerator | 96,619,114,100,365 |
| Signed terminal width | 193,238,228,200,731 |
| First compatible single field | 193,238,228,697,089 |
| Least-max compatible split fields | 14,123,009 and 14,155,777 |

The split product is 199,922,165,972,993. The two native batching rows hold four head panels each. Two within-row rotations followed by the row exchange fold all eight heads. Six within-row feature rotations act on identical copies of the same feature values. Once the head fold replicates each residual across panels, feature wraparound preserves the intended sequence. At degree eight, the reference uses signed negacyclic multiplication, exact evaluation in actual Galois index order, coefficient automorphisms and a two-field CRT. It returns `(10, −8)` for two residuals and `155` for the centered energy. Neither toy field can independently center the energy. [Exact feature indexing](249-feature-readout-spec.md) · [B248 independent codec](248-quadratic-prepared.md)

## Phase discriminator

The fresh canonical BGV gain and value tensor alone carries the `t² e_g e_d` term in the normalized decoder argument. Using just its variance term, the frozen B248 Bernstein model puts the first-tensor Q threshold at least 111 bits for one field or 63 bits for the two-field design. Those are lower bounds on the sufficient test, with the other error and clear terms omitted. The fit leaves the repeated head-fold errors, square, quotient and key-switch errors open. A square of the same noisy residual has different dependencies from a product of two fresh independent operands. Marcolla, Murru and Urani analyze these dependencies and rotations separately. Their average-case model is a related approach. [Dependent BGV phases, §§4, 6.2](https://arxiv.org/html/2611.30499v1)

For the early-low price point, the proposed evaluator first drops a limb on the degree-two tensor, before low relinearization and rotations. A drop by d subtracts t times the actual remainder phase and divides the adjusted normalized argument. Before relinearization that remainder is `ρ₀+ρ₁s+ρ₂s²`, with the public BGV scale changed by `d^-1 mod t`. The source records the degree-one and degree-two triangle terms as diagnostics. The canonical probe isolates the subsequent square and feature fold. It grants a centered clean low residual, uses the actual prime d of the priced width and the corresponding honest scale `d^-1 mod t`, then computes the complete energy polynomial at the full ring dimension. All three priced fields wrap 63 coefficients and corrupt all 32 query energies, even in that zero-error subcase. At `t=14123009`, `q0=16580609`, `d=549755486209`, the first query `(259,421)` should have energy residue 13,836,606 and instead has 2,588,630. Its maximum unwrapped energy coefficient is 4,310,765,973,545,232,479. The single-field peak is about `8.097e32` at `q0=1125899904679937`. Independent verification reproduced all wraps and readouts via a degree-4096 subring inverse and direct coefficient products. This falsifies the canonical clean representative at the priced early-low endpoints. Other post-drop representatives and the late square remain outside that witness. [BGV modulus switching](https://eprint.iacr.org/2011/277) · [Existing integer lowering model](../../Mollu/KeylessColumns.lean)

## Deployment decision

The table preserves two-prime requests, Q1 residual and Q0 energy. The stock logarithmic schedule uses one relinearization bank twice, three high-cap Galois keys and six low-cap Galois keys. The split price grants exact common material across fields, based on the same realized secret, ordered bases, native singleton decomposition and payload identities. Independent request masks remain distinct. The B249 figures are bound to its archived two draws and the same workload; BGV figures are format and coefficient forecasts.

| Both-state transaction | B249 native CKKS | One BGV field | Two BGV fields, common bank |
| --- | ---: | ---: | ---: |
| Seeded serialized keys | 4,719,952 B | 4,719,952 B | 4,719,952 B |
| Recurrent native frame bytes | 2,360,950 B | 2,360,950 B | 4,721,900 B |
| First native frame and key bytes | 7,080,902 B | 7,080,902 B | 9,441,852 B |
| Tight recurrent, with modeled headers | 1,996,406 B | 2,025,078 B | 2,264,300 B |
| Tight first, with modeled headers | 5,962,694 B | 4,946,886 B | 4,080,188 B |

The tight alternatives give q widths `(50,61)` and `(24,39)` under the 61-bit per-prime screen and assume a 17-bit P. These prices omit the additional phase margin that might be necessary for correctness. The recurrent difference also survives relaxing the individual width cap. For the single field, retaining Q1 and using even the independent minima of 111 total bits and 48 bits at Q0 gives a coefficient floor of 2,015,232 B against CKKS's 1,994,752 B. The equivalent composed schedule uses only high-cap `rotate(32)`, row exchange or CKKS conjugation, and relinearization. It reduces the modeled native first transaction to 4,720,758 B in CKKS and the single BGV field. The two-field version costs 7,081,708 B. This replaces nine Galois applications with 256 per field or CKKS packet. Model a fresh 32-byte seed per independently encrypted request in all arms. With composition, tight frames and seeded requests, the projected first totals are 3,311,830 B for CKKS, 2,916,566 B for one BGV field and 2,473,900 B for two. The recurrent totals rise from CKKS's 1,332,950 B to 1,343,190 B and 1,490,348 B. Seeded request frames and composed operation counts are modeled interventions. The early-low-residual geometry is a different output contract and its tested canonical representatives fail the energy gate.

The remaining first-use tight estimates require a late-square native phase gate before any timing. Inspect the full folded residual phase, its dependent square, the actual signed quotient and every post-drop feature rotation at the priced Q/P basis, then check both states and actual frame bytes on the same inputs. The conditional estimate supplies no evidence that P at 17 bits can meet that gate. Scale-invariant tensoring has a distinct error and auxiliary-basis budget. Kim, Polyakov and Zucca provide the direct BGV/BFV comparison. Keep it separate from the rejected early-low canonical shape. [BGV and BFV exact arithmetic](https://eprint.iacr.org/2021/204) · [Pinned alternate tensor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L373)

## Reproduction

Protocol frozen at `4af321d`. The exact calculation ran under one cooperative CPU on macOS ARM64, CPython 3.12.12, binding the B219 public fixture, B170 model references and B249 native raw SHA-256 `f031ce62c2ad473c5ff7e8e60862bb5946d79a824640f8b0d9e43b0385fae3e8`. Both B249 draws are checked for actual Q/P, shared key shapes and first/recurrent totals. The modular work uses exact public arithmetic. Encryption correspondence, timing, memory residency and concrete security remain open. [B249 measured receipts](../../benchmarks/batch-249-ckks-rms-energy-raw.json)

```sh
python3.12 -B -m experiments.stories_b250_split_rms_energy --verify
```
