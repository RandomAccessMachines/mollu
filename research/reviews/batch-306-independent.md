# Batch 306 independent review

The frozen complete-transaction comparison passed its joint target.
Dense early-drop BGV took **20.06% less paired median wall time** and
used **7.09% fewer tight packet bytes** than recentered CI-CKKS m166
in the eligible fresh-client campaign. All 12 blocks favored BGV.
The result covers the two-stage classifier with public plans preloaded
on one CPU process and the two fixed input packets.

## Protocol and realization

I audited spec `0b6df06d55e567ef4945b5af8213b22a86c6aa84`, driver
`b7bcaf33f09aca8e4ddb505d210f7c009530dfae` and clean compiled source
`0af935d8fc096bf052d84b448da8e5ade8ad6641`. The timed transaction
body is byte-identical to B304's compiled source. BGV keeps its original
Q chain, joint score centers, frame identity, two drops and exact
integer release. The CI arm changes only to the B305 m166 scale and
ordered final score centers. I checked the actual scale tags, original
model digest and recentered frame contract in each recorded block.
The prepare and launch checks bind the B305 native qualification and
the independent review by their archived SHA-256 digests. The B304
refusal remains a strict replay rejection under the shared runner.

Both arms preload public weights, serial workspaces and frame and codec
descriptors. The transaction starts before private setup, runs both
encrypted layers and actual drops, and ends upon rounded score
delivery. It includes fresh key and private codec creation, encryption,
local packet pack/open and the Q0 release decode. Preparation,
diagnostics and hashing are outside the timer. BGV and CI use
different rings and modulus chains, empty P and zero evaluation keys.
Matched cryptographic security and peak live memory remain open.

All 12 blocks used the intended six AB and six BA orderings. Each arm
used one fresh client on the same 4,096-slot B303 warmup and a different
fresh client on the same 4,096-slot B301 timed packet. I regenerated the
ordered features and found zero overlapping rows between the two
fixtures. The observed ordinals are 0 through 47, and every serialized
client-key distinctness check and packet identity check passed. The
experimental unit is one pair of independent client draws, with the
input fixed across pairs.

## Paired result

| Quantity | Dense BGV | Recentered CI m166 |
|---|---:|---:|
| Median complete wall time | 62.634313 ms | 78.356896 ms |
| Median process CPU time | 62.717000 ms | 78.442500 ms |
| Median cumulative allocation | 45,232,504 B | 58,986,656 B |
| Total GC cycles in 12 timed requests | 18 | 22 |
| Request plus reply | 6,553,632 + 1,280,032 B | 6,946,848 + 1,484,832 B |
| One-time public preparation | 8.856333 ms | 2.920042 ms |

I computed ratios from raw integer durations, treating the pair as the
experimental unit. A/B paired median wall ratio is exactly
`4878624810784743 / 6102845293591889`, about 0.799401685. The
paired median difference is −15.671062 ms. The observed ratio range
is 0.454464–0.821562, with inclusive quartiles 0.790727, 0.799402 and
0.803927. The AB and BA wall median ratios are 0.799402 and 0.799066.
The paired median CPU ratio is 0.800035 with difference −15.640000 ms.
The raw BGV frame saves 598,016 B. The 0.95 paired median threshold,
12-of-12 direction gate and smaller-actual-packet condition all hold.
These quantiles describe the twelve pairs.

| Block | Order | Wall A/B | A minus B wall (ms) |
|---:|:---:|---:|---:|
| 0 | AB | 0.799765 | −15.751208 |
| 1 | BA | 0.821562 | −13.722500 |
| 2 | AB | 0.803665 | −15.246959 |
| 3 | BA | 0.790818 | −16.762500 |
| 4 | AB | 0.787521 | −16.831499 |
| 5 | BA | 0.812508 | −14.561501 |
| 6 | AB | 0.454464 | −74.153084 |
| 7 | BA | 0.804714 | −15.242083 |
| 8 | AB | 0.799038 | −15.590916 |
| 9 | BA | 0.793417 | −16.498167 |
| 10 | AB | 0.802227 | −15.228125 |
| 11 | BA | 0.790454 | −16.558000 |

Block 6 stays in the primary result. CI measured 135.927084 ms wall
and 106.134000 ms process CPU there. Its 60.939833 ms encoding and
42.761375 ms first layer exceed their other-block medians of
42.195000 and 16.402042 ms. The 58,986,656 B allocation equals the
CI median, and two GC cycles are within its observed one-to-three
range. These ledgers localize the elapsed-time variation without
identifying its cause. As a descriptive sensitivity, omitting block
6 gives median wall ratio 0.799764931, difference −15.590916 ms, and
median CPU ratio 0.801303771 across the remaining 11 pairs.

## Accuracy and execution binding

All 48 recorded transactions satisfied the sampled contract. BGV
reported zero hidden and final error in both fixtures. CI maximum
hidden and final complex errors were 0.0004400578 and 0.1243130135 on
warmups, and 0.0003638963 and 0.1053594671 on timed requests. I
independently recomputed the exact original integer targets at the
recorded extrema, checked their complex distances and checked the
reported rejection counts. Every timed or warmup CI score met the
unchanged 0.25 pre-round gate. Both profiles returned the original
rounded scores on these fixtures.

UUID `31ac7aef-22a7-40a1-aef9-8de370a6f63d` is the first eligible
execution. The expected manifest identifies the tested source,
configuration, command and prepared executable. I checked its bind
to the observer and raw receipt through UUID, configuration and
file digests, and matched PID, parent PID and execution intervals.
The reservation covered the observed run on Darwin arm64 with Go
1.25.2, GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=2200MiB. The observer
recorded five parser-successful checks including preflight and exit,
maximum gap 2.114855313 seconds and zero competing processes at the
sampled instants. Coverage of competing processes is sampled.
The runner exited 0 and the strict replay admitted the new artifact.

The evidence covers in-process transport and the declared classifier.
The B305 homogeneous packet obstruction still limits an arbitrary-input
interpretation of CI m166.

```sh
bundle=benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d
python3.12 -B -m experiments.replay_b304_dense_fresh_client "$bundle" --verify-summary --require-eligible
```

Campaign SHA-256
`bdeec51eac2691e7e4a9cee5062ff10a9f43d0b7eb838407645d2b048cfe782c`.
I used source inspection, independent integer target and raw-statistic
checks, and archive replay. The encrypted run and process observation
come from the archived campaign.

[Frozen protocol](../batches/306-recentered-dense-client-spec.md) ·
[Bound campaign](../../benchmarks/batch-306-recentered-dense-client/31ac7aef-22a7-40a1-aef9-8de370a6f63d/) ·
[CI qualification scope](batch-305-independent.md)
