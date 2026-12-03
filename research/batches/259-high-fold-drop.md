# Batch 259 · One drop after the high feature sum

Moving all six folds and the affine center to Q1 recovered every exact energy at the three original BGV fields. Both signed releases passed the fixed `5e-4` gates against the prepared and model references. B258 already had an exact low square, then lost all 32 queries at the first wrapping low fold. The change preserves coefficient headroom until the final rounding. Both layouts require more first-packet bytes under the native object ledger. The single-field layout ties native recurring bytes and loses tight recurring bytes. The split-field four-key layout has a modeled fixed-width first-packet advantage and higher recurring bytes. [Frozen protocol](259-high-fold-drop-spec.md) · [Exact receipt](../../benchmarks/batch-259-high-fold-drop.json) · [B258 early-aggregate-drop control](258-late-bgv-square.md)

## Exact result

The oracle reconstructs B258’s canonical scale-one high residual from the signed F10/F12 inputs. It checks the normalized square against the ordinary BGV physical tensor on every coefficient. It applies each signed automorphism at `Q=q0·d` and checks every decoded slot against a separate running feature sum. The unwrapped six-step coefficient map retains coefficients `i=0 mod 64` in the `Y=X^4` ring and multiplies them by 64. The exact comparison covers all 4,096 coordinates of each granted subring input. The resulting 32 energy values are replicated at all feature and head positions. The high affine term is the centered field representative of `−9·2^44` at scale one. [Exact driver](../../experiments/stories_b259_high_fold_drop.py) · [Pinned ordinary tensor and rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

For a centered high normalized coefficient `A`, the physical body is `g=t⁻¹A mod Q`. The counterfactual lowers the degree-two aggregate with `rho=center_d(g mod d)` and checks the exact quotient `(A−t rho)/d` against `t(g−rho)/d mod q0`. Both masks and their remainders are zero in this grant. The low ciphertext’s modular scale is `d⁻¹ mod t`. The exact replay checks every degree-two lowering coordinate and the final signed CRT readout. Every high fold, high affine step and final low coefficient stays inside its centered interval in each field. The earlier low-fold placement first corrupted all 32 queries at shift 128 in the single field and shift 32 in both split fields. [B258 receipt](../../benchmarks/batch-258-late-bgv-square.json) · [B259 stages and residues](../../benchmarks/batch-259-high-fold-drop.json)

| Plaintext field | Largest absolute low decoder argument | Centered low radius | Wrong energy slots |
| ---: | ---: | ---: | ---: |
| 193,238,228,697,089 | 324,806,933,845,749 | 562,949,952,339,968 | 0 |
| 14,123,009 | 6,778,505 | 8,290,304 | 0 |
| 14,155,777 | 6,698,448 | 8,290,304 | 0 |

Both signed releases recover all 2,048 residuals and 32 energies and agree on the exact F22/F44 integers. Maximum residual error against the prepared and model references is `4.059014e-4` and `4.763996e-4`, respectively. Maximum normalized energy error is `2.548069e-4` and `3.248253e-4`. All energies lie strictly in the existing chart. The high residual remains a Q1 output. [CRT and accuracy receipt](../../benchmarks/batch-259-high-fold-drop.json)

## Packet decision

Each model charges three Q1 request objects, the Q1 residual and the Q0 energy for each field. It prices the two active singleton rows of each high key over Q0, Q1 and a granted 17-bit P limb. The split model shares compatible bank material between fields and charges separate data frames. The six distinct high feature keys are disjoint from the three existing head Galois keys. The four-key `{32,64,128,512}` variant composes two rotations and pays eight feature switches and six additions per field. Word-object prices use the B250 inventory. Tight prices use fixed-width prime-bit coefficients and the same frame headers. B254’s sizes come from the selected actual seeded key objects and issued frames, with tight encoding modeled on those objects. [B250 inventory](250-split-rms-energy.md) · [B254 native control](254-native-four-key-fold.md) · [Byte receipts](../../benchmarks/batch-259-high-fold-drop.json)

| Layout | First word-object / tight bytes | Recurrent word-object / tight bytes |
| --- | ---: | ---: |
| B254 compact CKKS | 6,556,390 / 5,520,102 | 2,360,950 / 1,996,406 |
| Single field, six high keys | 10,227,014 / 7,269,702 | 2,360,950 / 2,025,078 |
| Single field, four high keys | 8,653,798 / 6,220,774 | 2,360,950 / 2,025,078 |
| Split fields, six high keys | 12,587,964 / 5,542,844 | 4,721,900 / 2,264,300 |
| Split fields, four high keys | 11,014,748 / 4,887,132 | 4,721,900 / 2,264,300 |

Promoting the six keys from Q0 to Q1 increases the seeded word-object bank by 3,146,112 B in either layout and changes the expanded coefficient inventory from 9,437,184 B to 15,728,640 B. Four high feature keys use 12,582,912 B of expanded coefficients. The split four-key tight model saves 632,970 B on the first packet and adds 267,894 B per subsequent packet. The cumulative modeled benefit holds through three requests. All of these BGV figures are forecasts, including the favorable split-bank sharing. Comparisons concern prepared inputs and both output states. They leave joint security open. [Exact inventory](../../benchmarks/batch-259-high-fold-drop.json)

Stock Lattigo automorphisms accept degree-one inputs and outputs. The byte model grants another use of the already resident high relinearization key before a native high fold. Relinearization, switched phases and nonzero mask remainders still need validation. A native fold of an unrelinearized degree-two ciphertext would need a separate switching construction. Retain the split four-key result as a short-use tight-codec forecast. A native follow-up would first test actual nonzero remainders and headroom with the same retained primes, using compatible high relinearization and the priced four-key schedule. The word-object and recurrent losses close the runtime branch at this stage. [Pinned RLWE automorphism](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go)

Independent review constructs nonzero component masks for the same high phase whose centered remainders corrupt the low readout. The positive transparent comparison establishes placement feasibility for its granted representation. A deployable method needs to account for the complete remainder phase and the cost of keeping or converting the encrypted output. [Independent review](../reviews/batch-259-independent.md)

## Reproduction

```sh
python3.12 -B -m experiments.stories_b259_high_fold_drop --verify
```

The exact replay passed on CPython 3.12.12 on macOS ARM64. B258’s replayed profiles, source and raw receipt and the pinned B254 native receipts are bound by hash. Verification scope is the local standard-library replay. Standard BGV modulus switching supplies the remainder rule. The contribution is a placement discriminator under fixed published profiles. [BGV](https://eprint.iacr.org/2011/277)
