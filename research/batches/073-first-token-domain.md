# Batch 073 first-token accuracy boundary

The first composition screen extends the Batch 072 pretrained
single-query FFN to the actual first-token model inputs. An
exploratory binary64 evaluation found a worst-token error above
the existing gate. Freeze the replay at `615703f980e5fe159e0cd964420be8d3584e7cc0`
with the established accuracy limits and no changes to the gate
fit, scales or vocabulary. This is a public numerical screen.
[Previous gate](072-odd-stride-ordinary-output.md) · [Pinned model capture](../../experiments/capture_stories_ffn.py)

At position zero, each attention head has exactly one causal key.
Its softmax weight is one. The model uses eight query heads and
four value heads. Repeat each value head twice in the grouped-query
head order. Thus `W_O` composed with the repeated `W_V` is one
public map. For every embedding `x`, compute layer zero's
attention residual `a = x + W_O W_V^rep RMSNorm_att(x)` and
apply `RMSNorm_ffn(a)`. Use the checkpoint's actual two norm
weights and the source's `1e-5` epsilon. Recover the Batch 054
BOS input within `1e-6` before trusting this calculation.
[Pinned llama2.c forward](https://github.com/karpathy/llama2.c/blob/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c) · [Pinned checkpoint](https://huggingface.co/karpathy/tinyllamas/tree/cbffbc90324256436c13dc6b4592c82c1e716354/stories260K)

Evaluate all 512 checkpoint token IDs as independent position-zero
inputs. Compare exact-form SiLU evaluated in binary64 against both
the unchanged complex-step polynomial and its real Chebyshev
gate control. Hold both output projections and all weights fixed.
Apply the Batch 072 limits of 5% aggregate and 15% maximum
per-row relative error. Record input and gate ranges, squared-norm
normalization inputs and the failing token IDs. Compare the two
polynomial controls before attributing any boundary failure to the
complex step. A failure stops this profile's full-vocabulary branch
before an encrypted composition. The endpoint is the public screen
at the original fit parameters.

## Result

The analytic single-token predecessor agrees with the pinned BOS
input within `4.23e-7`. The 512 normalized vectors cover gate
coordinates from `−1.07905` to `0.90785`. Two tokens exceed the
fit interval in at least one coordinate. Token 340 alone misses
the relative output gate for both polynomial controls.

| Clear polynomial | Aggregate relative error | Token 340 relative error | Maximum absolute error at token 340 |
| --- | ---: | ---: | ---: |
| Real Chebyshev | 0.460% | 45.97% | 0.23276 |
| Complex step | 0.456% | 36.04% | 0.18421 |

The independent pinned C forward pass drives the same counterexample
and reproduces the BOS input. The direct real polynomial also fails,
so changing only the CKKS layout or the complex extraction cannot
fix this profile's full-vocabulary contract. These errors occur
before encrypted evaluation. The Batch 072 sampled accuracy and
the original BOS-only application scope remain separately supported.
Even an encrypted result within `5e-4` per feature of the recorded
polynomial can change that 64-feature result by at most `0.004` in
L2. For the C witness the polynomial is more than `0.53` away
from a reference of norm less than `1.48`. The triangle inequality
still forces relative error above 35.5% on that fixture.

Refit at the same degree for the public extended domain and test
both the full token roster and the prior held-out sequence traces
before spending an encrypted composition run.
[Raw receipt](../../benchmarks/batch-073-single-token-domain.json) · [Independent pinned C replay](../reviews/batch-073-independent.md)

The numerical screen reproduced byte for byte locally under the
pinned Python and NumPy environment. The complete repository gate
passed on the same Darwin ARM64 host as Batch 072.

The command consumes the checkpoint and the
[Batch 054 fixture](../decisions/batch-054.md#replay).

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_first_token_domain \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --fixture .check/b054/encrypted-fixture.json
~~~
