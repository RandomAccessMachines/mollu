# Batch 065 exact conversion survives and the measured implementation loses

The two-source-limb recovery replaced bigint in the ambiguous carry, and
the shift filter skipped all reciprocal work on the uniform cohort.
Both cases satisfy the exact identity proved in Lean. Go matched the
independent centered CRT result on all 48 case inputs including warmups,
two target bases, and two cohorts. The stock float path and fused float
control agreed with each other, including their deliberate midpoint
failures. The exact implementation misses the frozen timing gate.
[Frozen protocol](../batches/065-adaptive-integer-extension.md) · [Lean proofs](../../Mollu/AdaptiveCarry.lean) · [Independent review](../reviews/batch-065-independent.md)

| Targets and input | Stock median | Fastest exact median | Fastest exact | Paired exact/stock |
| --- | ---: | ---: | --- | ---: |
| One limb, uniform | 69.083 µs | 113.007 µs | Shift and refine | 1.632 |
| Three tensor limbs, uniform | 116.984 µs | 271.997 µs | Shift and refine | 2.314 |
| One limb, midpoint-heavy | 69.146 µs | 107.092 µs | Fixed mixed radix | 1.538 |
| Three tensor limbs, midpoint-heavy | 117.418 µs | 156.656 µs | Fixed mixed radix | 1.331 |

The exact candidates won zero of ten uniform pairs for each basis.
The midpoint stock control disagreed with the exact target on 35,867
of 81,920 target words and 107,601 of 245,760 target words, respectively.
The exact paths still agreed. The carry needed the two-limb correction
on 76,891 of 81,920 midpoint coefficients at either basis and zero on
the uniform inputs. Neither set estimates a distribution of deployed
ciphertext states.
[Raw timing, seeds and outputs](../../benchmarks/batch-065-adaptive-extension-m1max.json) · [Paired summaries](../../benchmarks/batch-065-adaptive-extension-replay.json)

The measured arms have the same coefficient input and output lengths.
Median online allocations in the exact paths were zero. Native stock
allocated a median 666 and 891 bytes per call in the uniform shapes.
The same process reached 21,446,656 bytes RSS through all arms and
references. The fused float control was also slower than stock, at
1.529× and 2.261× paired median on the uniform shapes. Disassembly in
the independent review identifies a difference in call granularity.
The local target dot function is called once per coefficient per
target. Stock's inner function handles eight coefficients per call.
This rules out the measured implementation as a speed improvement and
leaves a matched batched carry microkernel comparison open.
[Allocation and disassembly review](../reviews/batch-065-independent.md)

This was a diagnostic campaign on Apple M1 Max and Darwin ARM64.
It used Go 1.25.2, Lattigo v6.2.0, one worker, and GOGC=100.
Two disjoint one-call warmups preceded ten paired blocks per shape
and cohort with 96 calls per arm and five rotations of the forward
and reversed arm order. Preparation and validation stayed outside
timing. The local Prune FHE agents were idle at preflight. No
cooperative reservation was held. A half-second sampled process
bracket observed system activity. The raw and timing records carry
the same runtime identity, executable hash, source hash and result
hash. No tensor or network timing is inferred.
[Observed process bracket](../../benchmarks/batch-065-adaptive-extension-process.json)

## Reproduction

Recreate the exact regression and replay the archived campaign.
The retained executable digest can be checked with the optional
binary argument for the original build.

~~~sh
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -v \
  -count=1 -run '^TestBatch065ExactCenteredExtension$')
python3 -m experiments.adaptive_extension_replay --check-current-sources \
  | diff - benchmarks/batch-065-adaptive-extension-replay.json
~~~

The following runs the same benchmark using a fresh receipt. Exact
timing values and executable digest depend on the environment. The
archived local run additionally sampled the actual child PID with
ps at 0.5 s and saved SHA-256 over the resulting JSON.

~~~sh
mkdir -p .check/b065
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly \
  -p=1 -c -o ../../.check/b065/quantized.test)
export MOLLU_B065_SOURCE_REVISION="$(git rev-parse HEAD)"
export MOLLU_B065_SOURCE_SHA256="$(cd experiments/quantized && cat \
  adaptive_extension_test.go adaptive_extension_timing_test.go reciprocal_crt_test.go \
  stories_ffn_rebalanced_bgv_test.go go.mod go.sum | shasum -a 256 | cut -d' ' -f1)"
export MOLLU_B065_BINARY_SHA256="$(shasum -a 256 .check/b065/quantized.test | cut -d' ' -f1)"
export MOLLU_B065_EXECUTION_ID="$(uuidgen)"
export MOLLU_ADAPTIVE_EXTENSION_TIMING_RECEIPT="$PWD/.check/b065/$MOLLU_B065_EXECUTION_ID.json"
GOMAXPROCS=1 GOGC=100 .check/b065/quantized.test \
  -test.v -test.run '^TestBatch065AdaptiveExtensionTiming$'
~~~
