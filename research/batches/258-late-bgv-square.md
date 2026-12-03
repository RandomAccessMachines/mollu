# Batch 258 · Late BGV square passes the drop and fails the low feature fold

The ordinary high square and its degree-two modulus drop preserve every squared field slot in the clean B250 test at all three priced bases. The subsequent level-zero feature folds introduce coefficient wraps and corrupt all 32 final query energies in both signed CRT releases. The same residual also survives a separately dropped copy. That copy preserves a residual-only reply, while both residual-and-energy contracts fail. Retain the B249 implementation for the paired states and close this schedule at the frozen bases. [Frozen protocol](258-late-bgv-square-spec.md) · [Exact receipt](../../benchmarks/batch-258-late-bgv-square.json) · [Native B249](249-ckks-rms-energy.md)

## Fixed-scale discriminator

The probe grants the B250 F22 folded residual as a canonical centered high lift at scale one. It uses the full degree-16,384 layout. Redundant head panels reduce the polynomial calculation to the degree-4,096 subring `Y=X^4`. The replay verifies the actual exponent order, both codec rows, independent Horner samples and selected coefficients of the signed convolution. Staged coefficient hashes and wrap witnesses use this subring with ambient indices recorded explicitly. All three fields retain the same 32 token pairs and 64 features pinned by B250. [B250 arithmetic and fixtures](250-split-rms-energy.md)

For each high squared argument `A`, the probe verifies the transparent body `t⁻¹ A mod Q` and its signed remainder `rho` modulo `d`. The exact quotient is `(A−t rho)/d` with the honest low scale `d⁻¹ mod t`. An independent body-rounding calculation agrees on every coefficient. The low feature routines include each individual signed automorphism, addition and `q0` reduction. Finishing with integer additions without the low centering recovers all field energies under the same scale and public bias. Thus the first discrepancy lies in the fold, after an exact high square and drop. [Pinned tensor, modular scale and rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) · [Coefficient rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go)

| Field | Peak integer high square | Peak signed post-drop quotient | First failing shift | Wraps at first failure | Final wrapped coefficients |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 193,238,228,697,089 | 12,505,651,683,703,183,749,010,407,411,945 | 96,544,147,558,587 | 128 | 21 | 61 |
| 14,123,009 | 67,979,033,959,321,845 | 7,057,063 | 32 | 694 | 63 |
| 14,155,777 | 69,147,135,590,916,653 | 7,081,866 | 32 | 727 | 63 |

At `t=14,155,777`, the first fold doubles the integer constant argument `6,855,451`. The result `13,710,902` becomes `−2,869,707` at `q0=16,580,609`. At the final output, query `(259,421)` has scale-correct field word `1,318,457` before wraps and `5,812,809` after them. The corresponding expected and actual words are `182,665,152,772,253 → 51,839,635,554,313` in the single field and `1,778,942 → 7,337,338` in the other split field. The one-field and two-field releases each miss the `5e-4` energy gates on all 32 queries. Maximum model energy errors are `1.08518` and `1.32303`. All 2,048 residual integers are exact at both Q1 and the separately dropped Q0 copy. Both copies retain the prepared and model residual maxima of `4.05901e-4` and `4.76400e-4`.

At fixed `d`, avoiding all wraps in these final integer energy arguments requires `q0 ≥ 12,339,043,765,122,817` for the single field and `q0 ≥ 902,912,513` for the split pair, or at least 54 and 30 bits against the priced 50 and 24 bits. These are exact no-wrap thresholds for the exhibited arguments. Alternate representations, moving feature folds, and numerical acceptance with some wraps have separate obligations. No new prime selection was made.

With ordinary square followed by rescale, an input scale `s` gives output scale `s²/d` in the plaintext field. In the split field `t=14,155,777` the dropped prime has no square root. Lean verifies primality and the nonsquare witness using Euler's criterion, so no such public input scale yields unit output scale in that field. The tested `d^-1` configuration and ciphertext error are separate. [Frozen statement](258-square-scale-lean-spec.md) · [Lean proof](../../Mollu/BGVSquareScale.lean) · [Independent review](../reviews/batch-258-independent.md)

## Wire and evidence boundary

| Both-state output | Native-format first and recurrent B | Tight forecast first and recurrent B |
| --- | ---: | ---: |
| B249 measured CKKS, high residual | 7,080,902 and 2,360,950 | 5,962,694 and 1,996,406 |
| One field, high residual | 7,080,902 and 2,360,950 | 4,946,886 and 2,025,078 |
| One field, separate low residual copy | 6,818,742 and 2,098,790 | 4,697,014 and 1,775,206 |
| Two fields, high residual | 9,441,852 and 4,721,900 | 4,080,188 and 2,264,300 |
| Two fields, separate low residual copy | 8,917,532 and 4,197,580 | 3,760,668 and 1,944,780 |

All BGV figures are forecasts. They retain B250's shared high relinearization bank, three high head keys, six low feature keys and optimistic 17-bit auxiliary prime. The low residual copy saves a limb on the returned residual and adds a drop on that copy. Its output check uses the same trusted signed CRT and fixed references as the high copy. Neither frame saving qualifies a paired deployment at these bases because both energy releases miss. Encrypted upstream residual formation, dense-mask remainders, key-switch error, joint security and native performance remain unmeasured. [B250 byte model](250-split-rms-energy.md) · [B249 native frame inventory](../../benchmarks/batch-249-ckks-rms-energy-raw.json)

Late lowering is established technique. The lab's B214 early/late comparison already qualified a different fixed prepared coefficient receiver and isolated failures from early lowering. B258 applies the placement question to B250's dependent square and subsequent feature fold. The failure localizes a requirement on this continuation, with no claim of a new general modulus-switching method. [BGV modulus switching](https://eprint.iacr.org/2011/277) · [B214 attribution](214-delayed-coefficient-fold.md)

The protocol was frozen at `6e38a2e8d230a4f9f71d7435364109826d53e883`. CPython 3.12 replays the exact receipt and verifies the SHA-256-bound fixtures, signed CRT results, stage diagnostics and both original B249 native draw inventories.

```sh
python3.12 -B -m experiments.stories_b258_late_bgv_square --verify
```
