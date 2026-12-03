# Batch 212 · The shared square statistic misses the projection gate

One denominator across all heads avoids the multiplication tree of
independent denominators. The tested cross-head polynomial still
misses the trained projection gate. An exact finite witness gives
worst-feature error of at least **0.0005154656671** against **0.0005**.
The bound covers the fixed statistic and the declared conditioned
coefficient cap. This batch stops before encrypted work.
[Frozen gate](212-shared-projective-spec.md) ·
[Witness and cost receipt](../../benchmarks/batch-212-shared-projective.json)

## Arithmetic and evidence

For normalized gaps \(x_h\), use \(s=\sum_h x_h^2/8\) and
\(D=1+\beta s\), where \(|\beta|\le1/4\). The projected output is
the F14 mean plus \(\sum_h d_h\{A_h(x_h)+sB_h(x_h)\}/D\).
Every \(A_h\) is odd with degree at most 31, and every \(B_h\) is
odd with degree at most 15. The common denominator stays in
\([3/4,5/4]\) throughout the public box. If a fit passes, the encrypted
RMS candidate carries the residual numerator and uses the existing
projective identity with the epsilon term multiplied by \(D^2\).
The normalization in THOR operates within individual attention rows.
The B194 Padé design composes positive denominators per head. This
batch tests an approximate shared denominator for the actual
head-weighted sum under the same output criterion.
[THOR](https://eprint.iacr.org/2024/1881.pdf#page=9) ·
[B194 measured-model screen](194-projective-pade.md) ·
[Projective identity](../../Mollu/ProjectiveRMSNorm.lean)

On the 2,144 B193 seed equations the first numerical fit gives
negative slack. It misses an omitted training component by about
0.01312. The second fit adds the 256 worst omitted components.
Its 192 nonzero dual weights witness a positive numerator slack
after bounding every conditioned Chebyshev coefficient by 1,024.
The public training pool contains 4,095 token pairs. The reserved
pairs and RMS checks never entered coefficient selection.
[Equation generator and exact verifier](../../experiments/shared_projective_attention.py)

Write each signed inequality as \(u_i^T\theta-b_i\le0\), where
\(\theta\) contains the two polynomial families and \(\beta\).
For nonnegative weights normalized to sum to one, consider their
weighted sum. Replacing each coordinate of \(u_i\) with its nearest
Q64 integer divided by \(2^{64}\) widens each dual column bound by
at most \(2^{-65}\). Then
\(-\sum_i\lambda_i b_i-\sum_j C_j|\sum_i\lambda_i u_{ij}|\) is a
lower bound on the largest numerator slack, for coefficient caps
\(C_j\). This is positive in the exact replay. Since the admissible
denominator is at most 1.25, dividing the lower bound by 1.25 and
adding the original threshold gives the stated component-error
bound. The solver proposes the witnesses. Exact integers and
rationals decide the comparison. The checkpoint-backed replay
also rederived every witness row and matched its binary64 target.

## Cost boundary

B168 uses real and imaginary slots for independent value features.
Combining two real branches in \((T_{16}-is)(H+iB)\) is algebraically
valid at half the feature capacity. Its modeled 14 products cannot
be used as a full-throughput comparison. Charging the separate
branches at the actual complex-panel boundary gives 18 products
including the dot, versus B168's 16, at ideal depth five after the
dot. The modeled bank is 52,433,750 B versus a measured 64,493,158 B
for B168. This counts the increased Q1 caps for the head rotations
and grants compatible scaling. Reusing B177's duplicate replicas
would need a paid mask and replica fold. None of the cost figures
certifies an encrypted backend or comparable security.
[B168 projection](168-shared-weighted.md) ·
[B177 physical layout](177-delayed-first-layer.md)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B -m experiments.shared_projective_attention --verify --statistic equal-square
```

The receipts can also use `--check-model /path/to/stories260K.bin`
to reconstruct the public witness rows. Generation uses the same
script with `--checkpoint /path/to/stories260K.bin` and the pinned
NumPy 2.3.5 and SciPy 1.18.1. The local generator and checkpoint
replay ran on macOS ARM64 with CPython 3.12.0. B213 tests two
separately frozen statistics before closing this family.
[B213 resolution](213-projective-statistics.md)
