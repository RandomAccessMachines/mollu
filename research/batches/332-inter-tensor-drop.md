# B332 a real early prime drop preserves the parents and still loses the cross

The real Q2 drop preserves every parent word in 7,543 distinct-prime profiles under the common compact CKKS packet budget. Each of those profiles fails the next ordinary BGV tensor before either feature-fold order begins. Close the extra-prime-drop substitution for the declared exact phase and chosen prime roster. [Frozen protocol](332-inter-tensor-drop-spec.md) · [Exact replay](../../experiments/stories_b332_inter_tensor_drop.py) · [Receipt](../../benchmarks/batch-332-inter-tensor-drop.json)

Keep the B331 row-local signed coefficient producers U, V and B at level Q2. The original factor words use the same F13 differences. With the granted zero masks, an actual drop of d=Q2 maps a normalized coefficient A to the integer quotient `(A - T*rho)/d`, where `rho` is the centered representative of `A/T modulo d`. The quotient therefore represents the same word at scale `d^-1 modulo T`. The F24 release uses this level-Q1 parent. The F40 cross uses the ordinary product of the Q1 V and B quotients and has tag `d^-2 modulo T`. Its hypothetical Q1-prime drop would multiply that tag by `Q1^-1 modulo T`. No producer is independently centered, issued again, or raised. [B331 row-local model](331-row-local-heads.md)

| First gate | Width tuples |
|---|---:|
| Frozen prime rule supplies no distinct splitting tuple | 1,044 |
| Raw Q2 producer exceeds its exact phase domain | 728 |
| All Q1 parents pass the drop, then Q1 cross tensor fails | 7,543 |
| Complete schedule passes | 0 |

The roster contains every admitted width triple and one reproducible distinct prime witness for each, chosen largest-first from Q2 to Q0. Q0 exceeds T. The other two primes may be smaller than T. The physical lane reference uses the original cleared factors and signed folds. For each stage, replacing an integer lift by its centered representative subtracts a modulus multiple in each coefficient. A multiple with nonzero residue modulo T changes at least one lane because batching is invertible and the active modulus is coprime to T. At the raw producer gate the largest possible multiple in this roster is smaller than T. The quotient and tensor checks use actual modulus-multiple residues and do not need that bound. The receipt preserves the lexicographic outcomes, a hash of all exact witness records, and independent lane checks on three selected profiles.

The common packing grant charges three Q2 input frames, one Q1 release and one Q0 energy. Its cost is `2048*(5*b0 + 4*b1 + 3*b2)` coefficient bytes. Appending the smallest possible 17-bit splitting limb to [44,57] already costs 1,021,952 bytes, 24,576 above the 997,376-byte CKKS control. Varying the three widths reduces that cost but also trades a larger dropped prime against a narrower retained Q0Q1 product. The cheapest tested profile with all parents correct uses [44,17,34] and 798,720 bytes. The smallest recorded nonzero cross wrap multiple is 192,984 at [44,29,50] and 995,328 bytes. Across 44 distinct dropped primes that preserve the parents, no second tensor qualifies. Both figures omit the cost of realizing compact input packing and the eventual encrypted normalization.

This is a clean-model refusal at the exact high tensor stage and selected prime witnesses. It excludes neither alternative primes outside the rule nor a circuit that deliberately tolerates an inexact internal representation. It gives no noisy correctness, performance, or security conclusion. The next design should change the cross representation or complete packet contract before reopening a paid native run.

Local reproduction used Python 3.12.12 on macOS 27.2.1 arm64 in a cooperative one-core lease. This is an exact deterministic fixture with no random draws or timing claim.

```sh
python3.12 -B -S -m experiments.stories_b332_inter_tensor_drop --verify
```
