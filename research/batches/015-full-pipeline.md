# Batch 015 frozen full-pipeline confirmation

## Hypothesis and comparator

One resident aggregate return row is deployed on each arm. The native
arm uses the one-P aggregate and Lattigo v6.2.0 native inplace Trace.
The candidate uses the asymmetric aggregate and the exact division
grouped Trace with the minimum-bound indexed 14-row partition. Both
use the same realized dense-to-sparse key and compatible realized
native one-P suffix keys. The prepared suffix preserves CtS, EvalMod,
StC and the two-diagonal application from Batch 014. Independent
primitive tests compare it to stock at an identical input and key set.
The grouped return uses its original contiguous groups. Fresh
single-row issuance, prefix trimming and stage-dependent selection are
excluded from this experiment. [Source and manifest runner](../../experiments/ckks/minimal_pipeline_campaign_test.go)

The layout pilot used two exploratory key draws and the same pre-Trace
ciphertext for both exact kernels in each pair. Both layouts qualified.
The indexed/contiguous ratio was 1.00075 across four paired observations.
Both layout differences and order effects were below the declared 3%
threshold. The declared tie rule chooses indexed for confirmation.
The subsequent full-pipeline pilot loaded both complete manifests
successfully and took about 70 seconds on the shared M1 Max host. Both
workers' peaks fit the 8 GiB guard. [Layout protocol](015-layout-selection.md) · [Layout raw](../../benchmarks/batch-015-layout-pilot-m1-max.json) · [Separate deployment pilot](../../benchmarks/batch-015-pipeline-pilot-m1-max.json)

## Fixed contract and experiment

- Compile the unchanged Go runner from `3f3103c43d8d8978d8b4c0e06fdbefa872d84d18`
  plus this protocol and pilot evidence. Raw files record the actual
  compiled revision. Use N=32768, 128 complex slots, the existing ordered
  17 Q primes and exact integer P0=72057594038321153, P1=786433. Report
  the full basis products and both workers' dependency closures.
- Use the original public projection and scaling. A trial starts at
  level zero. Each worker uses its own first projected ciphertext for
  cycle two, dropping to level zero without rescale. The clear reference
  applies the same projection twice. Each output must be degree one and
  batched, with level 2, scale 2^31, NTT and normal ordering, 128 complex
  slots, and finite complex absolute error at most 2e−4.
- Freeze four independent key blocks with two distinct timed inputs in
  each, for eight paired observations. Blocks use native-first,
  grouped-first, native-first, grouped-first process order. Each process
  loads only its manifest, prepares public data, and runs one untimed
  two-cycle warmup. Fixture IDs are `1600+10*draw+index`, with index
  zero reserved for warmup. The bounded public waveform varies
  magnitude, phase and harmonic as defined in `pipelineFixture`.
  Pilot IDs start at 1500. Secrets, keys, errors and encryptions draw
  fresh private entropy. Pair by input hash within each key block.
- Run serial worker processes in a reserved CPU window with
  GOMAXPROCS=2 and GOMEMLIMIT=6800MiB. Processes use ordinary filesystem
  caching. All online timings include the two state copies, level drops,
  warm-evaluator ops, normal online allocations and lightweight stage
  wall times. The initial copy preserves the input for pairing. Keeping
  both outputs allows auditing and a real sequential cycle. Reading,
  key or public matrix preparation, warmups, fingerprinting,
  output serialization and trusted decryption are outside online time.
  The peak includes process setup, warmup and online up to the end of
  timed evaluations, before output files and diagnostic decryption.
- Stop after the fixed four blocks and retain failures. A missing
  worker, missing measurements, bad pairing or chaining, invalid
  manifest, metadata violation, nonfinite metric or projection failure
  fails acceptance on the newly produced file. Preserve observed
  process errors and out-of-gate results for diagnosis.
- Primary metric is paired whole two-cycle latency. Use the median
  candidate/native ratio and absolute difference, with medians by
  independent key block and process order. Record dispersion with
  descriptive ranges and quartiles. Four key draws are the
  independent sampling units.
- A practical latency improvement is at least 5% in the primary
  paired median with lower paired median in every key block. A material
  deployment memory improvement is at least 10% lower live key payload
  with a corresponding reduction in observed post-load heap and RSS
  medians. Report any disagreement as a scoped trade-off. Summarize
  both cycles' absolute, RMS and imaginary errors under the common
  gate. Sampled precision differences can motivate a separate study.
  This batch makes no uniform error or matched-security inference.

The raw manifest's row groups label the per-row signals at generation.
For a return aggregate they identify the streamed constituent signals,
whose idempotents sum to the full Q signal. The worker loads one row.
A shared Galois identifier only allows reuse when basis, orientation,
groups, representation and serialized material agree. The relin
entry's consuming Q interval is an envelope over EvalMod, while
encoded DFT factors, conjugation, repacking and application have
specific use levels. [Dependency manifest](../../experiments/ckks/minimal_pipeline_keys_test.go)

## Command

~~~sh
cd experiments/ckks
GOMAXPROCS=2 GOMEMLIMIT=6800MiB MOLLU_PIPELINE_MODE=confirmation \
  MOLLU_PIPELINE_LAYOUT=indexed MOLLU_PIPELINE_REPORT=/tmp/mollu-b015-confirmation.json \
  go test -p=2 -timeout=10m -run '^TestMinimalPipelineCampaign$' -count=1 -v .
~~~

## Isolation provenance

Two complete executions passed the in-run gates and failed timing
isolation. A third was terminated when an overlapping estimator
was identified. Preserve the preregistered source, four blocks,
layout and output gate for a fresh repeat. From the same source,
prefix the Go command above with
`python3 /path/to/mollu/experiments/observe_cpu_window.py /tmp/mollu-b015-window.json`.
The observer uses process samples every two seconds. Replay the newly
produced campaign with that window using
`experiments/replay_batch015_review.py --campaign … --window …`.
The observer supplements the shared CPU reservation.
[Actual conflicts and rejected timing windows](../../benchmarks/batch-015-overlap-evidence.txt)
