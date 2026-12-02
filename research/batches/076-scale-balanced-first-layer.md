# Batch 076 move scale across the normalization and linear-map boundary

Freeze factor 64 after four small encrypted prefix trials, before
running the target-ring comparison. The stock degree-ten CKKS
evaluator correctly represents the energy coordinate at `N = 1024`
but exceeds `5e-4` on the first normalized vector. The tested scale
change leaves the fitted polynomial and all level budgets fixed.
Preserve the stock large-ring qualification independently.
[Batch 075 circuit and criteria](075-first-encrypted-layer.md) · [Focused prefix test](../../experiments/quantized/stories_first_layer_prefix_test.go)

Let `S = 2^34`. Ask the native inverse-square-root evaluator for
target scale `64*q` where `q` is removed by the normalization's
last product. That product then leaves the semantic normalized
vector at `64*S`. The public attention map uses plaintext scale
`q_att/64`, returning its output to `S` after the existing rescale.
At the FFN handoff, retag `64*S` to `S` and transport the factor
into the public coefficients by dividing W1 and W3 by 64. The
linear maps recover the same values in exact arithmetic. The
fixed power-of-two factor changes the rounding at both boundaries.
It raises the target scalar power precision and lowers the encoded
weight precision with the same modulus basis and ciphertext count.

Run the same target-ring qualification roster and paired endpoint
from Batch 075 for the scale-balanced profile. Both arms receive
the same factor. Timing follows only after the complete stage and
output gates pass. Use the same predeclared latency and byte decision
and report total bank bytes including the prefix unions. The
candidate is an internal precision correction to this CKKS
implementation and a test of FFN composition.

## Decision

The factor-64 scale transport improves the earliest target-ring
failure from `0.043814` to `0.0008402` on the BOS trial. The
attention residual and the second normalized energy pass with
maxima `7.651e-5` and `1.011e-4`. The second unweighted normalized
output still deviates by `0.013085` before W1 or W3 can introduce
additional quantization. At the observed BOS input, a complex
derivative envelope bounds the amplification of the measured
input perturbations. Those
observed perturbations could account for at most `2.996e-4` in
an exact second polynomial and product, so the native stage adds
the larger error. Both full-ring profiles stop before timing.
[Stage replay](../../benchmarks/batch-076-first-layer-replay.json) · [Independent scale check](../reviews/batches-074-075-independent.md)

~~~sh
mkdir -p .check/b076
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b076/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 076 qualification
python3 -m experiments.stories_first_layer_replay 076 --failure --check-current-sources
~~~
