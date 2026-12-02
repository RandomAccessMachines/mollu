# Batch 017 decision

Retain consumer-specific prefix capping for the measured native and
mixed deployments. It meets the frozen payload and observed-memory
targets for both. This is a deployment result for one-P native keys
and the existing two-cycle arithmetic. The single booked experiment
passed exact pairing and sample precision. Its runtime readings
remain diagnostic due to observed interference.
[Protocol](../batches/017-key-prefix.md) ·
[Construction and scope](../constructions/consumer-key-prefix.md)

## Full-ring comparison

Apple M1 Max, 64 GiB, macOS 27.2.1 build 26B131. Go 1.25.2,
Lattigo v6.2.0, GOMAXPROCS=2, GOMEMLIMIT=6800MiB, GOGC=100.
The two independently issued key blocks used the matched encrypted
waveforms 2001/2002 and 2011/2012 and disjoint warmups 2000 and 2010.
The order is ABCD then DCBA. Each process loads its selected bank
and feeds its own actual projected output into its second refresh.
There are four paired timed inputs and eight paired output cycles
for each full/capped comparison. The two inputs per key are
within-key observations.

| Trace and stored keys | Loaded coefficient MiB | Serialized bytes | Median post-load heap MiB | Median process peak RSS MiB | Median load seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| A Native, full | 3988 | 4,181,870,832 | 4200.29 | 5271.47 | 2.792 |
| B Native, capped | 3188 | 3,342,981,504 | 3400.20 | 4469.15 | 2.233 |
| C Mixed, full | 3868 | 4,056,035,472 | 4089.79 | 5200.16 | 2.646 |
| D Mixed, capped | 3068 | 3,217,146,144 | 3289.70 | 4400.22 | 2.079 |

The measured key counts and coefficient bytes match the exact
predictions in both draws. Native gains 20.06% and mixed 20.68%
in key payload relative to their own full-prefix banks. The observed
median RSS reductions are 802.32 and 799.95 MiB. Process high water
covers preparation, warmup and online work through the existing
checkpoint. Explicit return scratch is 22.25 MiB for all deployments,
and mixed retains 48.25 MiB of grouped Trace scratch. The paired
issuer derives 13 unique projected keys per key draw. Its parent
read and projection sums are 1.346 and 1.308 seconds. The capped
serialization and hash sums are 0.933 and 0.893 seconds. Those
charges exclude native/grouped parent generation. The paired
issuer reads recently written files under the normal filesystem
cache policy. Workers open only their selected manifest entries.

All eight paired output hashes agree for A/B and all eight agree
for C/D. Both cycles have the required metadata and the maximum
complex absolute error is $1.080\cdot 10^{-6}$ when rounded up,
under the $2\cdot 10^{-4}$ gate. The security proof obligation for
the full joint evaluation-key transcript and the uniform complex
certificate remain open. The certified catalog remains empty.
[Raw campaign and inventories](../../benchmarks/batch-017-capped-key-prefix/campaign.json) ·
[Independent replay](../../benchmarks/batch-017-capped-key-prefix/review.json)

## Timing disposition

The single started attempt took about 255 seconds. The runner,
two key blocks and 16 timed samples are bound to execution
`93892d17-6674-4a6c-b860-ddae426e8aef` and compiled revision
`0d8050343f519ae04142124ecd78bc7bfc5a04d7`. The cooperative Herdr
reservation covers it. The observer took 127 checks with a 2.121 s
rounded-up maximum gap and sampled four competing Chrome renderer
observations. The timing budget is closed. Record the median paired
ratios (capped/full) 0.993591 and 0.996629 as diagnostic and refrain
from making a latency target decision. Capped mixed versus capped
native has a diagnostic ratio of 0.955477. Ratios within individual
blocks differ, particularly for native capping, whose paired
medians are 0.984961 and 1.002974.
[Prepared and launch receipt](../../benchmarks/batch-017-capped-key-prefix/expected.json) ·
[Process observation](../../benchmarks/batch-017-capped-key-prefix/observer.json) ·
[Run log](../../benchmarks/batch-017-capped-key-prefix/process.log)

## What the stronger baseline changes

The native capped bank is the storage control. Mixed still saves
120 MiB of key payload from it, or 3.76%, and the sampled peak RSS
is 68.93 MiB lower. This misses the 10% mixed improvement target.
For the finite catalog with fixed return, $b=1$ if the shared first
Trace step is grouped and $k$ is the number of the other six grouped
steps. The compatible resident union costs $3188+100b-20k$ MiB.
The first step would add a 133 MiB grouped key and shrink its 153 MiB
native sibling to 120 MiB, since suffix consumers still need that
native key. A Trace-only replacement saves 20 MiB. The 128-choice
model has its unique storage minimum at mixed, 3068 MiB, above
2869.2 MiB. The modeled all-grouped cap is 3168 MiB. Its
full-pipeline cap was outside this run.
[Exact oracle](../../benchmarks/batch-017-key-prefix-oracle.json)

The next discriminating mechanism is stage-aware key residency under
a fixed byte budget and charged reloads. The capped suffix's largest
stage key set is 2007 MiB of coefficient payload. Loading every
stage independently would fetch about 5.21 GB of serialized keys
per mixed cycle. This provides room for a meaningful residence
reduction and a concrete reason to test reuses across stages
and cycles. [Continuation](../continuation.md)
