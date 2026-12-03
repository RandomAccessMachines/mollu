# Batch 213 · Two alternative statistics also miss the gate

The common-denominator candidate still misses the original
projection gate when its statistic is raw-gap energy or an
equal-head fourth moment. Keep the trained P47 projection. The
results close the three tested bounded families and preserve
the distinction from B193's broader coefficient statement for
independent odd polynomials.
[Frozen alternatives](213-projective-statistics-spec.md) ·
[B212 base case](212-shared-projective.md)

| Public statistic | Nonzero exact dual weights | Worst-feature error lower bound |
| --- | ---: | ---: |
| Equal-head normalized square | 192 | 0.0005154656671 |
| Raw-gap square | 192 | 0.0005166065239 |
| Equal-head normalized fourth moment | 191 | 0.0005161649944 |

Every bound exceeds the unchanged `0.0005` gate. Both new profiles
reject on the second fit after adding 256 of the original training
pool's omitted features. Their fixed coefficient cap, positive
denominator, and weighted projection contract are the same as
B212. The exact verifier uses the recorded signed inequalities and
checks their Q64 column rounding outward. Its checkpoint-backed
check reconstructs the token, feature, gap, F13 inputs and target
of each witness. These scopes leave independently designed mixed
statistics, nonlinear bases and a different encrypted representation
open. The held-out, RMS and native gates remain unexecuted.
[Raw-square witness](../../benchmarks/batch-213-projective-raw-square.json) ·
[Fourth-moment witness](../../benchmarks/batch-213-projective-equal-quartic.json)

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B -m experiments.shared_projective_attention --verify
```

See B212 for generation and full checkpoint verification. These
results favor testing a different protected value representation
with charged transport over deeper fitting of the same shared
denominator.
