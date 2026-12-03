# Batch 174 · Encrypted first-block continuation

Both CKKS schedules carry the actual encrypted attention output through
the model's skip, RMSNorm, SwiGLU and final residual. The composed arm
passes the pilot. The shared-power arm fails the existing normalized-gap
gate on both packets at N=32,768. It passes the later sampled accuracy
gates. Preserve the negative result and use the composed arm as the
qualifying first-block reference on this fixture.
[Frozen protocol](174-paired-first-layer-spec.md) ·
[Native pilot](../../benchmarks/batch-174-paired-first-layer-pilot-raw.json) ·
[Replay](../../benchmarks/batch-174-paired-first-layer-replay.json)

## Construction and evidence

The workload starts from separately encrypted projected Q/K/V and the
true skip. A shift of 32, 64, or 128 broadcasts head zero inside the
stride-256 paired complex layout. When the positive shift crosses the
head period the source feature advances by one. The prepared W1/W3
maps correct that carry in the public weight indices. The two complex
planes take z and its conjugate to form the joint hidden coordinate.
The fixed B092 primitive yields the SwiGLU approximation. A paired
complex W2 map and head fold at Q0 produce the added FFN contribution.
The final ciphertext is degree one at Q0 and scale 2^34. The two
physical replicas both contain the same 32 independent pairs. Values
in nonzero output head lanes have no output guarantee and would need
to be accounted for in any following model layer.
[Go driver](../../experiments/quantized/stories_pair_layer_test.go) ·
[Independent dense and cyclic layout oracle](../../experiments/stories_pair_layer.py)

Lean's `head_zero_offset`, `positive_fold_feature`, and `two_plane`
prove the indexing and algebra used by the public maps. Sampled
encrypted checkpoints check the model, scale, level, and precision
correspondence. The Lean theorems have no encryption, noise, or
backend-refinement claim.
[Lean statements](../../Mollu/PairLayer.lean)

The public fixture uses the pinned Stories260K checkpoint
`b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`.
The weight-block digest shared by the two implementations is
`c266b296ab25327db55c088bc9ce93411e606786c74499e2170cee2e6e70c9aa`.
The dense and cyclic schedules agree within 3.89e-16 on the affine
coordinate and 4.58e-15 on W2 after folding. The fixed fitted layer
differs from the original model by 0.509% aggregate and 2.460% on its
worst row on these particular 33 pairs. The FFN contribution is
checked separately. The wider finite screen in the independent review
limits the scope of both the radius and fidelity tests.
[Public fixture](../../benchmarks/batch-174-paired-first-layer-fixture.json)

| Pilot outcome | Composed | Shared-power |
| --- | ---: | ---: |
| Gap error, disjoint warmup | 2.998e-6 | 1.234e-5 |
| Gap error, 32-pair packet | 3.093e-6 | 1.424e-5 |
| Fitted layer complex error, packet | 3.015e-4 | 3.156e-4 |
| Original model FFN relative error, worst packet row | 6.981% | 6.983% |
| Original model layer relative error, worst packet row | 2.463% | 2.464% |
| Serialized evaluation bank | 1,624,303,966 B | 1,539,366,526 B |

The gap threshold remains 1e-5. The shared bank uses 84,937,440 fewer
serialized bytes in this nonqualifying pilot. That count includes all
provisioned keys, including the diagonal evaluator's declared identity
entry. It measures neither residency nor a passing deployment. Public
prepared coefficient arrays account for 159,383,552 B for the common
MLP. The annotated pilot timings used one key draw in composed-first
order under an ordinary scheduler lease. No qualified paired timing
was attempted. The larger N and Q bases preclude transferring the
B171 time ratio. Conventional QP size is about 773.22 and 739.22 bits
respectively. Joint related-key security and comparable concrete
security remain open.

## Reproduce

The archived run used macOS 27.2.1 arm64 on Apple M1 Max, Go 1.25.2,
Lattigo v6.2.0, GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=4000MiB. Source
file digests and the executable digest are in the raw receipt.
Generate a local oracle with
`python3 -m experiments.stories_pair_layer --checkpoint /path/to/stories260K.bin`.
The committed fixture is the pinned numerical reference for the Go
replay. Floating-point generator results can differ across numerical
libraries. Use structured numerical comparison for a regenerated
reference. From the repository root:

```sh
python3 -m experiments.replay_pair_layer
root="$PWD"
go -C experiments/quantized test -c -o /tmp/mollu-paired-layer.test
cd experiments/quantized
env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB \
  MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
  MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B154_FIXTURE="$root/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B170_FIXTURE="$root/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B174_FIXTURE="$root/benchmarks/batch-174-paired-first-layer-fixture.json" \
  MOLLU_B174_CHECKPOINT=/path/to/stories260K.bin MOLLU_B174_MODE=pilot \
  MOLLU_B174_RECEIPT=/tmp/mollu-paired-layer-new.json \
  /tmp/mollu-paired-layer.test -test.run '^TestBatch174PairLayer$' -test.count=1 -test.v
```

The archived native command exited nonzero after saving both arms and
labeling the failed gate. A fresh run samples new key and encryption
material. It is a separate correctness observation. The archive replay
recomputes the declared disposition without pretending to draw keys.
