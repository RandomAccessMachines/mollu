# B329 release-anchored cross energy moves the wrap to the fold

Reusing the F22 release as the energy anchor brings one literal cross-energy tensor within the existing BGV basis and preserves all three finite output contracts. Both fold schedules then fail. A relaxed exact width calculation also rules out a strict recurrent byte advantage over equally packed CKKS for this tensor contract. Close the branch before a native campaign. [Frozen protocol](329-release-anchor-spec.md) · [Exact replay](../../experiments/stories_b329_release_anchor.py) · [Receipt](../../benchmarks/batch-329-release-anchor.json)

The F22 release `R` supplies the anchor, whereas the F24 numerator `U` is reserved for the normalized output. With V at F17, the F38 word is `V*(R - 16*V)`. In F44 units the square difference `R² - (R - 32*V)²` is exactly 64 times that word. The replay uses the original encrypted-input factorization and both B266 release/transport targets. There is no extra encrypted division. The F5/F12 profile shares its difference family with R and introduces no new input families relative to B326.

| V gain/difference | F38 inclusive width | All-32 chart max upper | All-32 fitted max upper | All-32 model max upper | Disposition |
|---|---:|---:|---:|---:|---|
| F5/F12 | 2,224,543,044,403 | 0.000353410003 | 0.000343202493 | 0.000617583424 | Passes clear gates |
| F4/F13 | 2,224,747,464,743 | 0.000422437517 | 0.000506148765 | 0.000716107195 | Fitted holdout fails |

Fitted and model bounds include the full ±3/25000 inverse perturbation. For F4/F13 the adverse positive endpoint at held row 16, tokens [381,337], feature 35 has a rigorous error lower bound of 0.000506148764 against the 0.0005 fitted gate. The first eight rows pass. The F22 release still meets both original gates. [Finite reference definitions](../../experiments/replay_b323_rms_scalar.py)

At [44,57] Q bits and both degrees, the F5/F12 integer product and its isolated drop match every lane in the clean oracle. Drop-before-fold first fails at shift 128. Fold-before-drop first fails at shift 1024, whose signed sum wraps the constant coefficient. Its subsequent low output also fails. The F38 chart field is 2224543424513 at N4096 and 2224544710657 at N8192. The input R and V lifts are granted canonical with zero masks. [B326 quotient and signed fold model](326-cross-energy-phase.md)

| N | Paid recurrent coefficient bytes | Paid low/high seeded key coefficient bytes | Favorable recurrent lower bound for exact high tensor | Equal compact CKKS recurrent |
|---:|---:|---:|---:|---:|
| 4096 | 1,079,296 | 362,496 / 718,848 | 1,026,048 | 719,872 |
| 8192 | 1,331,200 | 974,848 / 1,691,648 | 1,265,664 | 997,376 |

For the fixed field and factor/lane layout, a nonzero centered lift wrap at the high tensor changes a coefficient modulo T whenever its modulus multiple has absolute value less than T. Plaintext evaluation is invertible and the Q product is coprime to T. Bounding the multiple at the smallest relaxed Q product validates that condition at both degrees. An exact match of all high tensor lanes therefore requires Q at least twice the maximum coefficient magnitude plus one. Enumerating the widths with the largest odd integer in each width gives the favorable cost floor above. This relaxation already omits later folds, nonlinear normalization, noise budgets, and seeded keys. The lower bound applies to the declared exact high tensor, and leaves open a different representation, an alternative layout, or a circuit using a weaker internal contract. It makes no security or timing claim.

B329 removes the initial literal B326 tensor failure by reducing the alignment multiplier and plaintext width. It leaves a later phase failure and a transport disadvantage under the common packing model. The next architecture comparison should recover information from a smaller producer or change the costed packet representation before reopening this statistic.

Local reproduction on macOS 27.2.1 arm64 and Python 3.12.12 used one cooperative CPU slot. The fixture and integer calculations use no random draws or external numerical libraries.

```sh
python3.12 -B -S -m experiments.stories_b329_release_anchor --verify
```
