# Batch 313 · Retained BGV wins through a live encrypted square

Retained BGV takes **44.97% less paired wall time** and sends
**34.47% fewer tight-frame bytes** than the qualified retained
H47 CI-CKKS control. The first eligible CPU campaign meets the
frozen joint target. It wins all twelve independent fresh-client
blocks and returns every required integer in both profiles.
[Frozen protocol](313-keyless-continued-client-spec.md) ·
[Raw observations and replay](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8) ·
[Independent review](../reviews/batch-313-independent.md)

## Complete transaction

| Preloaded N4096 plan | Median wall | Median process CPU | Median cumulative allocation | Request + two reply frames |
| --- | ---: | ---: | ---: | ---: |
| Retained BGV | 84.898 ms | 85.007 ms | 65,306,448 B | 11,431,008 B |
| Retained H47 CI-CKKS | 154.425 ms | 154.646 ms | 133,304,360 B | 17,443,936 B |

Each request has 4,096 occupied query positions and one fresh
private key. The server computes the two trained nonlinear layers,
forms the live encrypted difference of the first two original
scores, and squares it at degree eight. It returns ten original
scores and one square per query. Both arms use no evaluation keys.
BGV retains two limbs for the field square and has a one-limb original
reply. CI retains three limbs for its unrescaled square and two
for its original reply. Both original replies use raw projection
at the existing tags. The recovered field magnitude is well-defined
on the half-interval validated for this workload. Trusted release
uses that magnitude in BGV and rounding in CI. Release-only code
could instead square the original scores on the client. The
frozen service contract requires the server's live encrypted square.
[Retained BGV qualification](309-retained-bgv-square.md) ·
[H47 correctness](312-native-h47.md) ·
[Native transaction driver](../../experiments/quantized/two_stage_b313_live_square_client_test.go)

The paired median wall ratio is `0.5503053652`. Its descriptive
IQR is `0.540631–0.554232` and its range `0.524180–0.557937`.
The median paired wall difference is −69.051 ms and the process
CPU difference is −69.133 ms. BGV-first and CI-first wall ratios
have medians of `0.545026` and `0.552938`, respectively. Each
independent block uses a new key in each arm at fixed paired inputs.
All 24 timed requests and 24 disjoint warmups meet their gates.
CI's worst absolute square error is 0.026613 in timing requests
and 0.044104 in warmups under the strict half-unit gate. BGV passes
exactly, including the live field-square check. Across twelve timed
requests BGV triggers 13 garbage collections and CI triggers 31.
These counts and cumulative allocation differ from peak RSS or
live residency.
[Paired summary](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/summary.json)

| Stage median | Retained BGV | Retained H47 CI-CKKS |
| --- | ---: | ---: |
| Encode and encrypt | 41.062 ms | 70.541 ms |
| Request pack and open, separate medians summed | 10.111 ms | 13.538 ms |
| First encrypted layer | 16.497 ms | 27.600 ms |
| Second encrypted layer | 12.894 ms | 18.076 ms |
| Contrast, tensor and original reply projection | 0.523 ms | 0.852 ms |
| Both reply pack and open, separate medians summed | 1.360 ms | 2.361 ms |
| Decrypt and release the integer results | 1.547 ms | 20.469 ms |

Preparation outside the online span took 20.473 ms for BGV and
6.188 ms for CI in the recorded process. The complete time starts at
fresh private client setup, then charges all arithmetic and three
actual serialized frames through final integer delivery. Phase,
intermediate precision and frame-equality diagnostics are outside
this interval. The stage data localize much of the difference
to preparation of each encrypted request, the first layer and
trusted release. The isolated successor tensor is a small fraction
of the whole difference. The test measures preloaded plans and
in-process wire bytes. Physical network time and peak live memory
remain unmeasured. [Stage and allocation receipt](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/campaign.json)

## Execution, security scope, and next gate

The binding records Go 1.25.2 and Lattigo 6.2.0 on Apple M1 Max
macOS ARM64, GOMAXPROCS=1, GOGC=100, and GOMEMLIMIT=2200MiB.
The clean compiled revision is
`f6db6d68a1747d3ba73bf4fe690b1725c89bb4d6` and the executable
SHA-256 is `9fc3ff20f202fad20973730e25fcbfe248c5287e7cac5cae59d5e5d815abe5e5`.
The campaign SHA-256 is
`696c275203609f39712272bc3be5a3a1ae287a57d6936ff0e38ab0a82ac7aac0`.
The observer binds the source revision, native qualifications,
independent reviews, exact arguments, live process and artifact
hash. Six process checks report no sampled interference during the
7.722-second execution, with a greatest gap of 2.116 seconds.
The coordinated exclusive reservation covers that interval.
[Prune coordination](../../benchmarks/batch-313-live-square-client/prune-hold.json) ·
[Lease](../../benchmarks/batch-313-live-square-client/reservation-1.json) ·
[Launch manifest](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/expected.json) ·
[Observer](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/observer.json)

The exposed Q products have approximate log₂ sizes 147.456 for
BGV and 224.387 for CI, with empty P bases in both arms. Ring
structure and those exposures differ. This is a keyless CPU and
serialization result on the frozen classifier and square workload.
It leaves comparable concrete security, a compatible further
encrypted consumer and arbitrary-input correctness unestablished.
Ordinary prime retention, tensor products, finite-field batching
and canonical square roots have established precedents. The
workload-specific schedule and paired evidence are the contribution.
The decisive next comparison qualifies both actual public
transcripts at a declared common security floor and repeats this
same 4,096-query workload with its unmodified release gates.

```sh
bundle=benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8
python3.12 -B -S -m experiments.replay_b313_live_square \
  "$bundle" --verify-summary --require-eligible
```

For a fresh execution, prepare the pinned source with
`python3.12 -B -m experiments.observe_cpu_window prepare --mode classifier-live-square --output "$prepared"`.
Use an independent coordinated local reservation as in the
[established launcher](../handoffs/b306-recentered-dense-client.md),
selecting `classifier-live-square` with its own fresh attempt directory.
Record each new attempt before deciding eligibility. Archived raw data
support exact replay of the recorded checks and paired summary.
