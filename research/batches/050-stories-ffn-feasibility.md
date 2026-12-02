# Batch 050 transfer to a pretrained gated feed-forward block

Freeze on 2026-12-03 KST before scoring the authored traces.
Use layer zero of the pinned MIT-licensed Stories260K checkpoint.
The full block maps 64 real normalized features through two
independent 172-by-64 projections, SiLU, the product with the
up branch, and the 64-by-172 down projection. Compare all 64
outputs before the residual. Keep the 172 gate-product outputs
as a separate diagnostic. The client supplies the normalized
feature vector. The three weight maps and the gate product
belong to the candidate evaluator.

Use four authored calibration contexts and four different
held-out contexts, 64 teacher-forced positions per context.
Run the pinned llama2.c forward reference and capture the actual
input and output in the first feed-forward block. Compare to a
float64 matrix oracle built from the captured FP32 weights and
inputs. The held-out features and outputs are excluded from fit,
scale selection, and centering. That split measures transfer to
different contexts in the same pretrained checkpoint.
[Pinned checkpoint](https://huggingface.co/karpathy/tinyllamas/tree/cbffbc90324256436c13dc6b4592c82c1e716354/stories260K) ·
[Pinned implementation](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c)

## Candidate and numerical gate

For float output `Y`, the aggregate error is
`||Y_candidate-Y||F / ||Y||F`. The row error divides
its L2 residual by `max(||Y_row||2, 2^-20)`. Require an
aggregate error at most 0.05 and every row error at most 0.15.
Score the frozen polynomial families against both gates on
calibration and on the held-out split separately. This is a
finite-model fidelity requirement.

Fit five bounded degree families. For a shared activation,
perform least squares on the final down-projected outputs.
For a channel-specific activation, fit each gate-product
coordinate with a ridge of `10^-4 * trace(X^T X)/n_terms`
toward the shared fit. Test degree two with the exact odd
SiLU term `g/2`, degree two with all coefficients free,
and a degree-four shared rescue with `g/2` plus even powers.
The two quadratic policies each have a shared and a
channel-specific version. Keep SiLU approximation separate
from coordinate and weight quantization. SPA establishes
the odd/even decomposition and related CKKS controls.
[SPA §§3–5](https://arxiv.org/html/2610.32065v1#S3)

Use nearest-even dyadic quantization. The input scale
`Sx` comes from {8,16,32,64,128}. A single public weight
scale `Sw` for all three matrices comes from
{16,32,64,128,256,512}. The activation coefficient scale
`F` comes from {16,64,256,1024,4096}. If the degree is `d`,
the projections use denominator `Dg = Sx*Sw`.
For the integer projections `G,U`, the integer gate
product at channel j is
`U_j * sum_k c_(j,k) * G_j^k * Dg^(d-k)`.
The final integer down projection uses denominator
`F * Dg^(d+1) * Sw`. No clipping or intermediate
secret-dependent rounding belongs to this cut.

Search only calibration. Select the smallest exact
denominator among passing grid points per family, with ties
by the smaller worst-row error then aggregate error and
lexicographic scales. When the calibration gate is empty,
retain the run minimizing the maximum of the two normalized
error gates, and mark the family ineligible. Run each frozen
choice on held-out inputs once. Record the float-only case,
the selected integer numerator size, and the earliest failed
gate. Validate selected numerator evaluations with Python
integer arithmetic and compare to the floating grid path.

Center the exact final numerators per coordinate using the
calibration midpoint. Record the necessary span for *any*
single centered modulus under the sampled inputs, and the
required radius with the chosen centers. This scopes the
range bound to this degree, grids, and integer release.
The conditional exact-release comparison includes the final
down projection in both schemes. If the old small plaintext
basis cannot represent the resulting words, record a precision
and capacity result before implementing encryption. A
different scaling program or a joint output representation
is a separate research intervention.
