# Independent review of Batch 259

B259 passes the frozen transparent test at all three priced bases. Completing the feature sum and affine center before the drop recovers every field energy and both signed CRT releases. The split four-key candidate has a modeled first-packet advantage in the tight ledger and loses every native first-packet comparison. Keep B254 as the qualified two-state implementation. The BGV result supports a possible rounded-phase probe if short-use tight transport is the objective. [Frozen protocol](../batches/259-high-fold-drop-spec.md) · [Exact receipt](../../benchmarks/batch-259-high-fold-drop.json)

## Independent phase calculation

I matched frozen revision `c1435e81977fc4530964a055f476fe62df6e85e9`, author `a661202f485436df1ed1cd3ef58cfc4b9ed1a8e1` and receipt SHA-256 `b9712aa3db477d6a23499308f4159abae18c636c170d131bb6680e4eeb63ddd4`. I reconstructed the F10/F12 residual from B219, used the independent decimation-in-frequency inverse in the `Y=X^4` subring, and directly convolved the 64 surviving offsets of the signed square. The aggregate is `64·[R²]_64 + center_t(−9·2^44)`, with `[.]_64` retaining degrees divisible by 64. The exact high argument hashes agreed. The independent body-first rounding and subsequent Horner readout reproduced all 32 field energies per field and both signed CRT vectors. [Independent subring transform](../../experiments/review_b250_early_low.py) · [Candidate replay](../../experiments/stories_b259_high_fold_drop.py)

For the field `14,123,009`, the high constant coefficient is `4,350,658,173,400,698,185`. Its physical body modulo `q0 d` is `8,637,050,232,166,416,106`. The centered remainder is `117,916,845,298`, the rounded body quotient is `15,710,712`, and the low normalized constant is `4,884,567`. The full low polynomial gives field word `1,778,942` for `(259,421)` with the honest `d⁻¹ mod t` scale. The three clean low headroom margins are `238,143,018,494,219`, `1,511,799` and `1,591,856`, in field order. Both CRT releases give `−10,573,075,924,836` for the first centered F44 energy. The high residual stays at Q1 and all 2,048 signed F22 values agree. These exact releases retain the sampled B250 accuracy. [Recorded phases and scales](../../benchmarks/batch-259-high-fold-drop.json)

## Same high phase with a different low result

The transparent margin alone cannot establish invariance across masked representations. In the same degree-4,096 `Y` subring, let `S=1+Y+⋯+Y⁵`, `h=(d−1)/2`, `c1=hS` and `c0=t⁻¹A−c1S mod Q`, where `A` is the clean high aggregate. This is a degree-one representation under secret `S` with high normalized phase `t(c0+c1S)=A mod Q`. The new mask rounds to zero at Q0. At `Y⁵`, the clean aggregate is zero, `rho0=3` and `(rho1·S)[5]=6h=3d−3`. The signed quotient gives `−3t` there. Centering at `q0` changes the coefficient modulo `t` at each frozen basis. All changes lie in `Y⁰,…,Y¹⁰` because `S²` has degree ten and the later coefficients of `c0` are unchanged. The nonzero difference polynomial has at most ten roots, so at least 22 of the 32 distinct selected query roots differ. Direct Horner gave 32 changed field residues in each case.

| Field | Quotient at `Y⁵` | Centered at `q0` | Clean first query | First query with the new mask |
| ---: | ---: | ---: | ---: | ---: |
| 193,238,228,697,089 | −579,714,686,091,267 | 546,185,218,588,670 | 182,665,152,772,253 | 109,596,415,505,505 |
| 14,123,009 | −42,369,027 | 7,372,800 | 1,778,942 | 1,106,515 |
| 14,155,777 | −42,467,331 | 7,274,496 | 1,318,457 | 10,751,199 |

This witness concerns compatible degree-one representations and component rounding. It supplies neither a distribution nor a reachability result for outputs of the actual high relinearization and feature switches. The needed native check is the realized high phase and signed remainder phase together. High switch errors and the dependent square can also change the phase that reaches the drop. [Pinned BGV rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) · [Pinned component rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go)

## Charged keys and decision

The stock Galois routine accepts degree-one input and output. The favorable native adaptation would charge a second use of the existing Q1 relinearization key before the energy fold, retaining the earlier relinearization before head rotations. A Q1 feature key needs two seeded singleton rows over two Q limbs and the one P limb. The two Q0 keys omitted by B254 each had one such row over Q0 and P. The B259 Q1 Galois key size is 786,608 B in the word-object forecast, versus 262,256 B for a Q0 key. Q1 feature keys and head keys have distinct Galois identities. The same high-key bank may serve both fields only with compatible realized material, including common Q/P and secret. Their switched data paths and five frames remain separate. A general degree-two fold needs a separate justified switching path. [Pinned degree check](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go)

| Layout | Native-format first B | Tight first B | Native-format recurrent B | Tight recurrent B |
| --- | ---: | ---: | ---: | ---: |
| B249 direct CKKS, six Q0 feature keys | 7,080,902 | 5,962,694 | 2,360,950 | 1,996,406 |
| B254 compact CKKS, four Q0 feature keys | 6,556,390 | 5,520,102 | 2,360,950 | 1,996,406 |
| Single BGV, six Q1 feature keys | 10,227,014 | 7,269,702 | 2,360,950 | 2,025,078 |
| Single BGV, four Q1 feature keys | 8,653,798 | 6,220,774 | 2,360,950 | 2,025,078 |
| Split BGV, six Q1 feature keys | 12,587,964 | 5,542,844 | 4,721,900 | 2,264,300 |
| Split BGV, four Q1 feature keys | 11,014,748 | 4,887,132 | 4,721,900 | 2,264,300 |

The CKKS native-format totals sum measured object lengths. The proposed BGV objects and all tight-frame totals are modeled. I rebuilt all prices from the recorded headers and coefficient counts. Split six wins tight first against the direct CKKS bank and misses against B254. Split four saves 632,970 B in the tight first packet against B254 and adds 267,894 B per request. The modeled cumulative difference turns positive at request four. It counts 16 high feature switches for the two fields, plus six high head switches and four high relinearizations. B254 counts eight low feature switches, three high head switches and two high relinearizations. B252 also prices a one-Q0-feature-key CKKS schedule at 4,856,214 B tight first with 63 feature switches, a different modeled work point. [B249 control](../batches/249-ckks-rms-energy.md) · [B254 control](../batches/254-native-four-key-fold.md) · [B252 frontier](../batches/252-feature-fold-frontier.md)

The tight first-use trade-off supports at most a bounded correctness probe on actual high-relinearized split-field ciphertexts. Its key-switch error, rounded phase, exact field outputs and both signed releases should pass before considering timing. The current result establishes clean-phase placement. It leaves native precision, concrete security, actual tight serialization, live memory and speed open.

The official exact replay passed, as did the separate integer calculation against the retained receipt. The focused regression reconstructs the clean aggregate constant, checks the stock drop at every changed coefficient, and verifies each first query witness and all 32 changed roots per field. [Masked-drop regression](../../experiments/review_b259_masked_drop.py)

```sh
python3.12 -B -m experiments.stories_b259_high_fold_drop --verify
python3.12 -B -m experiments.review_b259_masked_drop
```
