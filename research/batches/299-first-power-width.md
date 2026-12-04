# B299 · First-power width separates the stored word and misses the inverse gate

**Close both width interventions on the frozen roster.** Three or four extra nominal bits remove the harmful first-word ambiguity on the complete 33-sector constant-source chart. Every tested layout still exceeds `5e-4` on the 20 fixed B291 phases, including with ideal arithmetic after the stored powers. Keep B291 as the transparent control. Its archived all-ideal continuation of the same encoded phase is within `4.08106e-4`. [Frozen specification](299-first-power-width-spec.md) · [Exact replay](../../experiments/stories_b299_first_power_width.py) · [Receipt](../../benchmarks/batch-299-first-power-width.json)

| First drop | Nominal bits | Upper bound on equal-tuple target range¹ | Scalar guard on replanned scales | Target error with ideal later arithmetic² | Target error with rounded factors/angles² | Rounded inverse chart |
|---|---:|---:|---|---:|---:|---|
| B291 | 0 | .00640903 | Pass | .0270147 | .0273910 | Inside |
| Public multiply | 1 | .00320452 | Pass | .00775402 | .0362218 | Inside |
| Prime-width transfer | 1 | .00320452 | Pass | .0160279 | .0209680 | Inside |
| Public multiply | 2 | .00165081 | Pass | .00516424 | 1.37232 | Outside |
| Prime-width transfer | 2 | .00165081 | Pass | .00530653 | .0473609 | Inside |
| Public multiply | 3 | .000873958 | Pass | .00248536 | 62.8362 | Outside |
| Prime-width transfer | 3 | .000873958 | Pass | .00256599 | .375902 | Outside |
| Public multiply | 4 | .000485532 | Reject | .000667766 | 1.71100e14 | Outside |
| Prime-width transfer | 4 | .000485532 | Pass | .00157578 | 177.596 | Outside |

¹ Displayed upward from exact squared bounds. The harmful-collision threshold is `2·5e-4`. The control and each 1-/2-bit row have a recorded exact harmful witness in the 1,089-point scan. The original B295 pair already separates at two bits. Different pairs still collide there. Both 3-/4-bit versions have 1,089 different tuples on that scan. ² Display summaries of outward enclosures on the fixed 20 phases. Each corresponding exact lower bound exceeds `5e-4`. Values outside the declared chart are diagnostics of the fixed polynomial. Both later-arithmetic columns use the ideal fixed F40 inverse polynomial. The rounded column additionally uses the exact rounded factor and angle model. Fresh ciphertext and Q1 inverse evaluation remain separate obligations.

The constant-input check keeps the first ciphertext's Q12 and scale as part of the tuple. Within each row all 33 sector output hulls are disjoint. If two centered input words yield the same stored value, nearest division by odd `q13` gives `2m·|s²−s′²|<q13`. The shifted words have the same sign within each sector, so `|s−s′|≤floor(q13/(4m·smin))`. The encoded energy width adds one input word for the endpoints' rounding. The squared derivative bound of `8/sqrt(9+7e)`, taken at the left endpoint of each band, bounds the continuous equal-tuple target gap. The right extension in the replay includes the other possible energy in the same band test. This scope is a deterministic transparent constant chart. The B295 example under an assumed adversarial additive-error envelope and the behavior of secret-dependent switch residues remain separate.

## What consumed the recovered precision

The Q13 public multiplication raises the represented scales of T₂, T₄ and T₈ by `m`, `m²` and `m⁴`. The leading factor baby has scale `A·q10·q11·q12/(S8·S4)` for each frozen factor target scale `A`. Its operand-to-accumulator ratio therefore grows as `m⁷`. Exactly comparing the eighth powers with one gives a largest permissible integer multiplier of eight for the replanned accumulator scales. Native scale simulation starts from T₁, so a guard pass here is conditional on using these replanned scales. Even at eight, the leading T₂ scalar rounds to zero in both factors. The represented T₈ error drops from about `2.13949e-5` to `2.07434e-6`, yet ideal later evaluation alone is still about five times over the gate. The rounded sine then reaches `.88821`, beyond `41/64`.

Moving prime width can relieve the guard. If the first scale gains a factor `v=q13/q13′` and q12 grows by `u=q12′/q12`, the leading ratio grows by `v⁷/u⁴`. The 4-bit case keeps all guard ratios below one and the exact QP below `2^430`. It still needs a better stored-power phase before the current ideal factors, and its rounded sine reaches `1.06707`. The variants increase phase resolution at one boundary and shift the precision burden of the same two-factor encoding. The geometry still models ten ciphertext products, twelve rescale calls and one Q13/P0 relin-key family before the angles. Public multiplication adds one degree-one scalar operation, while changed prime chains require matching newly generated keys. The comparative authority here is the transparent model.

Stop further first-drop boosts with these fixed stock factors and primes. An accuracy extension would need to change the downstream representation or its accumulator precision as well as the power states. Keep the existing B291 negative and use the exact first-word chart check to screen any future state that discards the original input.

## Reproduction

Run under Python 3.12.12 on macOS arm64. This is a lightweight exact CPU replay. No native execution, key issuance, benchmark, security estimate, or proof-kernel run was used for this batch. The exact comparisons bind the original B291, B295, B282, B286, B289 and B272 artifacts by SHA-256. Stock integer scale-up and rescale are existing CKKS operations. [CKKS](https://eprint.iacr.org/2016/421) · [Pinned Lattigo](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L427-L515) · [Independent review](../reviews/batch-299-independent.md)

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b299_first_power_width.py --verify
```
