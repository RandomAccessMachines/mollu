# Batch 322 · Smaller-message BGV wins the complete N8192 classifier comparison

Smaller-message BGV used **41.49% less paired median wall time**
and **30.10% fewer serialized bytes** than the qualified sparse
B319 CI-CKKS control. It also used **9.13% less paired median wall
time** than the same-basis B316 repeated-row BGV control, at equal
frame sizes. Every paired latency contrast favored the numerator
in all 12 eligible blocks. Select the B321 codec for the fixed
4,096-query N8192 classifier contract and retain both complete
comparison controls. [Frozen protocol](322-classifier-n8192-live-square-spec.md) ·
[Independent review](../reviews/batch-322-independent.md)

| Arm | Median wall | Median process CPU | Median cumulative allocation | Actual three frames |
| --- | ---: | ---: | ---: | ---: |
| A · B316 repeated-row BGV | 173.704 ms | 173.850 ms | 127,700,836 B | 23,563,360 B |
| B · B321 smaller-message BGV | 157.504 ms | 157.626 ms | 127,737,836 B | 23,563,360 B |
| C · B319 sparse CI-CKKS | 269.332 ms | 269.710 ms | 216,148,516 B | 33,708,128 B |

| Contrast | Paired median wall ratio | Descriptive IQR | Range | Median paired difference | Faster blocks |
| --- | ---: | ---: | ---: | ---: | ---: |
| B/C · Primary | 0.585090 | 0.582801–0.589850 | 0.572623–0.594943 | −111.483 ms | 12/12 |
| A/C | 0.647849 | 0.638963–0.651614 | 0.634912–0.656221 | −95.055 ms | 12/12 |
| B/A | 0.908702 | 0.899523–0.911568 | 0.889180–0.932657 | −15.977 ms | 12/12 |

All three clear the frozen 5% paired latency threshold. Frame size
improves against C by 10,144,768 B. B and A retain the same component counts,
full degree-8192 ciphertext polynomials, exact Q basis and all three
frame lengths. Their request, score and square frames contain
20,054,048, 2,560,032 and 949,280 B. C's contain 28,442,656,
3,993,632 and 1,271,840 B. All evaluation-key banks are empty.
The median B/C ratio is 0.585090 with B first and 0.585799 with
C first, six blocks each. The corresponding B/A ratios are 0.911316
and 0.904233. The quartiles describe the 12 independent block ratios.
[Paired raw statistics](../../benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934/summary.json)

## Timing and accuracy

The clock starts at fresh symmetric key and private codec setup.
It includes encoding, encryption, three actual frame round trips,
both nonlinear layers, the encrypted contrast and its live square,
and client decryption and integer recovery. Each arm produces ten
original scores and one separate square at all 4,096 logical queries.
A encodes the copied second row and releases only the required first
row on the clock. Redundant rows, intermediate correctness
checks and receipt hashing are inspected after the online span. B pays for
embedding and its trusted root averages. Public preparation occurs
once outside the clock and took 12.285, 21.317 and 7.434 ms for A,
B and C in this process.

| Online stage median | Repeated-row BGV | Smaller-message BGV | CI-CKKS |
| --- | ---: | ---: | ---: |
| Encode and encrypt | 87.828 ms | 72.778 ms | 122.976 ms |
| First encrypted layer | 32.984 ms | 33.053 ms | 55.266 ms |
| Second encrypted layer | 26.351 ms | 26.384 ms | 36.922 ms |
| Live contrast, square and score projection | 0.910 ms | 0.928 ms | 1.337 ms |
| Decrypt and release | 2.946 ms | 2.201 ms | 21.943 ms |

Relative to A, B's faster conversion accounts for most of the
complete gain. Both run essentially the same server arithmetic.
B's median allocation differs by 37,000 B from A and is 40.90%
lower than C's cumulative allocation. GC counts over the 12 timed
requests were 12, 10 and 30. Peak RSS, key residency and network
transit were outside this experiment.

Both BGV arms returned exact field and integer results. CI's
worst complex square error was 0.180727959 on the mixed timing
fixture and 0.131101482 on the synthetic warmups, under the strict
half-unit integer gate. The live and projected original-score
checks agreed, and the raw projection preserved 819,200 retained
words per CI operation. All 36 timed and 36 warmup transactions
passed. Each used a new private key. Inputs were paired public
fixtures fixed before collection. This is sampled accuracy.
[Checked observations](../../benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934/campaign.json)

## Execution, prior art and scope

The first started campaign used the clean compiled revision
`1995caf47455bc49ba340f18aafca9d852f0dc23` on Apple M1 Max
macOS 27.2.1 ARM64, Go 1.25.2 and Lattigo 6.2.0, with
`GOMAXPROCS=1`, `GOGC=100`, and `GOMEMLIMIT=3000MiB`.
The executable SHA-256 is
`09b6c77780d8d20da8da2472f3e0eff72be8b85c2916a42a2b19881aedba0eec`.
The raw campaign SHA-256 is
`d565348f1ed347e60a6808d397cf6d66179ba8a9bce7a7715985fa8980c161d1`.
The exclusive local reservation and agreed Prune hold covered the
17.949-second execution. The observer recorded 11 checks and no
sampled interference, with a maximum gap of 2.121 seconds.
[Reservation](../../benchmarks/batch-322-n8192-live-square-client/reservation-1.json) ·
[Launch manifest](../../benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934/expected.json) ·
[Observer](../../benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934/observer.json)

CRT batching, subring embedding and paired-root projection are
established algebra. The contribution is applicable reuse in
the complete model transaction, including its measured client
cost. The BGV phases use the bound from the existing canonical
field-square theorem for trusted integer recovery. That theorem
leaves correctness of a realized ciphertext phase to the native
checks. The exact BGV and CI Q products have log₂ sizes about
152.072 and 213.897, both below the same N8192 ordinary screening
reference. The ring structures and exposed bases differ. Both
profiles use 64 symmetric input masks per secret and expose no public
encryption key, evaluation keys or bootstrap keys. Security of
the realized ring transcripts and precision on other inputs remain
open. The tested classifier is a bounded learned model workload.
[Exact field-square theorem](../../Mollu/CanonicalFieldSquare.lean) ·
[B321 message chart](321-bgv-native-sparse.md) ·
[B314 exposure analysis](314-security-fairness-scout.md) ·
[Bossuat et al., Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

```sh
bundle=benchmarks/batch-322-n8192-live-square-client/f6cdb371-b9bb-47ae-a60f-7e8264fdc934
python3.12 -B -S -m experiments.replay_b322_n8192_live_square \
  "$bundle" --require-eligible --verify-summary
```

For fresh timings, prepare the pinned source with
`python3.12 -B -S -m experiments.observe_cpu_window prepare --mode classifier-n8192-live-square --output "$prepared"`.
Use a fresh series and exclusive coordination via the
[existing launcher](../handoffs/b306-recentered-dense-client.md)
with mode `classifier-n8192-live-square`. This evidence replay
preserves the actual recorded observations and acceptance checks.
