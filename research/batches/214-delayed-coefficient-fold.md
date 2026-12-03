# Batch 214 · Delay final lowering through the weighted head sum

The prepared BGV receiver passed its fixed native qualifier. One degree-two coefficient multiplication folded eight heads into each of 64 feature positions, followed by exact centered lowering of all three components and an ordinary one-row relinearization. A fresh paired diagnostic found 654 wrong field residues with early lowering and zero with late lowering on the same prepared encrypted inputs. A separate exact witness rules out uniform correctness for the fixed Q0 fields over the stock value-encryption error support even with perfect prior gain and mean phases. Keep the prepared late receiver and close the uniform stock-Q0 branch. [Frozen specification](214-delayed-coefficient-fold-spec.md) · [Exact receipt](../../benchmarks/batch-214-delayed-coefficient-fold.json) · [Native receipt](../../benchmarks/batch-214-native-delayed-coefficient-fold.json)

## Prepared receiver

The case uses the pinned `(259,421)` row, both high and fine gain fragments, `q=87961108481`, `P=4503599627763713`, and `t=40961,50177` at degree 512. Write the gain as `J=Σ_h j_h X^h` and the feature differences as `D=Σ_f,h D_fh X^(8f+7−h)`. A single product reads all eight terms at `X^(8f+7)` for every feature. The six positive degrees after 512 and degree 512 itself wrap only into positions 0 through 6. The high channel adds the F30 mean at the same selected positions. The selected high and fine residues represent F30 and F46, respectively. This is the reversed-block inner product of Cheetah §3.1, Eqs. 4–5. Here both multiplicands are encrypted and the last basis reduction is applied after multiplication. [Cheetah](https://eprint.iacr.org/2022/207.pdf#page=6) · [B211 field and value contract](211-factored-noise-maps.md)

The realized high ring has ordered ciphertext moduli `[q,P]` and the final BGV ring has ciphertext modulus `q` and evaluation-key auxiliary `P`. The issuer samples ordinary native symmetric masks on both high limbs. It applies the `P` multiplier to the gain and mean message before sampling their ciphertext errors. The high and fine products reuse the same realized native `qP` value ciphertext within each field/draw. The low relinearization key encrypts a function of the same Hamming-32 signed-ternary secret under that secret. The checks compare its secret representation on both limbs with the native high secret. Between fields and draws, fresh keys and masks come from the pinned Lattigo samplers. No equivalent-security claim or joint-key argument follows from this test.

For prepared phases `P(t⁻¹J+E)+η_G`, `t⁻¹D+η_D`, and `P t⁻¹M+η_M`, the ordinary tensor at scale one multiplies the product phase by `t` and the added mean carries no extra factor. With odd-`P` centered component remainders `ρ_i`, exact division gives the following phase in the coefficient ring modulo `q`.

```text
t⁻¹(JD+M) + Jη_D + D E + tEη_D
  + [η_G(D+tη_D)+η_M − ρ₀ − ρ₁s − ρ₂s²]/P
```

Thus an error `E` from an earlier lowering still enters the weighted product. The last correction enters after that product and includes the quadratic term until relinearization. The native code compares each component quotient using a coefficient reference with the actual ordered limbs, then checks the divisibility and the modular phase independently on the selected coefficients. The integer model assumes the advertised phase relations and signed representatives. The Go checks cover sampled native execution and explicit midpoint witnesses.

## Exact and sampled outcomes

| Evidence | Observation |
|---|---|
| Exact clean fold | 64 positions in each of four field/channel cases, with largest selected centered-table numerator magnitude 588,811,175 |
| Native sample count | Three independent fresh key draws per field and two channels per draw, giving 12 evaluations |
| Native lowering correspondence | 18,432 sampled component coefficients plus 12 synthetic odd-`P` midpoint neighbors, and 768 exact pre/post phase pairs |
| Native selected readout | 768 of 768 correct before and after relinearization, with no wrapped selected argument in these samples |
| Largest sampled coefficient error from final lowering or relinearization | 38 and 5, respectively, in raw phase units |
| Largest sampled absolute unwrapped decoder argument | 21,301,501,903 before relinearization and 21,301,451,726 after it, below the Q0 midpoint 43,980,554,240.5 |
| Relin material | One native key for the two channels in each field/draw, 16,480 bytes according to the native serialization-size method at degree 512 |

The exact `(t=50177, f=0)` control gives a `−2` local lowering correction from the quadratic mask term. It decodes to 15,809 with no earlier gain error even with the fixed value/mean error pattern. The same final correction with B211's prior `±2` gain-error corner decodes to 40,458. A second exact case uses actual feature 35 and value error `−10·sign(j_h)` on its eight taps. With no gain, mean or prior error the decoder argument is `−48,475,727,174`. Every possible degree-two local correction is at most `floor((1+32+32²)/2)=528` in coefficient units under the exact-`P` prephase. It leaves the wrap quotient at `−1`, so the result stays at residue 46,290 rather than 21,641. The value perturbations are in the stock sampler support. This is a deterministic envelope counterexample before relinearization. The prototype samples establish no failure probability.

Centered componentwise lifting of a value ciphertext from `q` would introduce a further compatibility obligation. In the exact `q=17,P=13,t=3` witness, two value bodies have the same low ciphertext and differ in high phase by `qX`. With a unit gain error the tensor difference contains `t·qX`. The centered lift decodes to 1 at coefficient one after lowering. Direct compatible `qP` issuance decodes to 0. Both checks use the same low input residue and the same input mask and secret. [Exact witnesses](../../benchmarks/batch-214-delayed-coefficient-fold.json)

## Paired lowering attribution

The early arm lowers the identical prepared gain and mean at degree one, takes the Q limb of the actual already-issued `qP` value and tensors at `q`. The late arm keeps the high basis through the multiplication. Each then relinearizes with the same realized low key. This second diagnostic uses three new draws per field with both fragments. The early gain error peaks at five or six coefficient units over the whole gain polynomial. The exact early reconstruction includes its product with `D+tη_D` before the scale-one centered decoder, and uses the realized `qP` value phase reduced modulo `q`. Both decoder references agree with native decryption at all selected positions. [Frozen attribution specification](214-early-late-attribution-spec.md) · [Raw paired observations](../../benchmarks/batch-214-native-attribution.json)

| Per-arm observations across 12 paired evaluations | Early | Late |
|---|---:|---:|
| Wrong residues before relinearization | 654 / 768 | 0 / 768 |
| Wrong residues after relinearization | 654 / 768 | 0 / 768 |
| Largest absolute unwrapped argument after relinearization | 778,954,014,951 | 18,694,893,999 |

Every early mismatch has a nonzero centered wrap quotient. Every one of the 12 field/draw/fragment pairs had fewer wrong residues with late lowering. The draws are the independent sampling units. Relinearization changed individual arguments, with the same per-feature failure sets retained. The receipt binds the shared realized ciphertexts and the actual serialized relin key. The two channels together each lower six components, early as four in high and two in fine, and late as three in each. Early uses one ciphertext limb in each tensor and late uses two. These are operation counts for matched prepared inputs, with measured precision outcomes and no runtime ranking.

## Boundary and continuation

The paid operations are one ciphertext–ciphertext multiplication per fragment, a high-channel mean addition, one three-component ModDown and one standard relinearization. The receiver starts from prepared gain, value and mean ciphertexts for one query. Encrypted gain production, earlier blind-rotation lowerings, conversion from the actual encrypted query/value layouts, and secure release/repacking of the 64 selected positions remain open. Full polynomial decryption can reveal unselected cross-feature coefficients, so the trusted diagnostics do not specify the output-release interface. Cheetah extracts designated coefficient positions. HERMES provides a separate point of comparison for charged sample packing. [Cheetah extraction](https://eprint.iacr.org/2022/207.pdf#page=7) · [HERMES](https://eprint.iacr.org/2023/1244)

The experiment supplies no whole-pipeline latency or storage comparison with the measured B168 boundary at 64,493,158 serialized key bytes and diagnostic median 206.968 ms. B216 tested packing up to 32 real queries in factors of `Y^b+1` with `Y=X^512`. The clean fold survives in all tested sizes. The value-only unit error box admits four queries per ciphertext with ideal remaining stages. At eight queries a concrete signed coefficient vector produces a wrong output. The next gate is to bind the four-query panel to protected gains and values and inspect the first realized phase mismatch with the priced maps and eventual encrypted release. [B168 measured comparator](168-shared-weighted.md) · [B216 exact packed screen](216-query-crt-head-fold.md)

## Reproduction

The exact replay regenerated its entire tracked JSON using CPython 3.12.10. Both native diagnostics used Go 1.25.2 and Lattigo 6.2.0 on macOS ARM64 under regular local two-CPU allocator slots, with `GOMAXPROCS=2`, `GOGC=100` and `GOMEMLIMIT=2500MiB`. Their receipts bind the source revision, fixture, respective Go test source and executable byte hashes. Fresh cryptographic entropy yields new residuals and hashes. This package compiled and both selected encrypted tests executed. No timing campaign or separate platform run was used for this result.

```sh
python3.12 -B -m experiments.delayed_coefficient_fold --verify
python3.12 -B tools/research_resources.py run \
  --owner mollu-b214-replay --kind experiment --cpu 2 --ram-mib 3072 \
  --scratch-mib 512 --wait-seconds 30 -- env GOMAXPROCS=2 GOGC=100 \
  GOMEMLIMIT=2500MiB MOLLU_B214_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B214_FIXTURE="$PWD/benchmarks/batch-214-delayed-coefficient-fold.json" \
  go -C experiments/quantized test -p=2 -count=1 -v \
  -run '^TestBatch214(DelayedCoefficientFold|PairedLoweringAttribution)$'
```

Set `MOLLU_B214_RECEIPT` and `MOLLU_B214_ATTRIBUTION_RECEIPT` to separate fresh absolute paths to retain new native records.
