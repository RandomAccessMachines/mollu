# Batch 206 independent review

I reviewed frozen protocol `c71bfcb`, the run source at `bfcfd1fd`, and execution `4c75f9e1-fa2b-4829-ac18-d9a47af2ba02`. I reran the bound audit with CPython 3.12.10 on macOS ARM64 and independently recomputed the statistics and gates from the archived native bytes. The campaign SHA-256 is `54f3762661b864a51ec706ae4b8929b19b4262e0ff10e23eef5092790bbfae42`. I verified actual executable SHA-256 `6587a1b5bd3ec3e9310e716bb0f844135b626e9b24c6f93ec614277e2277f400`, source digests, and expected, result, observations and process-log bindings. I ran no repeat encrypted campaign. [Frozen protocol](../batches/206-paired-consumer-rms-spec.md) · [Archived campaign](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/campaign.json)

```sh
uv run --offline --no-project --python 3.12.10 python -B \
  -m experiments.observe_b206_consumer_rms audit \
  benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02
```

## Correctness, pairing, and boundary

The four blocks follow composed-first, compact-first, composed-first, compact-first. Each has one untimed repeated warmup, then its complete fixed holdout and fresh packet in each arm. All 24 packet evaluations meet the respective B203 numerical and metadata gates, including all-slot energy, the original all-head inverse gate for composed P15, the consumer-specific head-zero inverse and inactive magnitude gates for compact P8, post-gamma and post-normalization inactive guards, and the trained head-zero output. The result has 16 timed observations and four independent key blocks. It contains 144 distinct encrypted request digests. Across the four blocks I found 104 distinct key artifact digests, with exactly six matched low-cap Galois artifacts within each pair and no material crossing blocks. The actual ordered modulus and caps agree with B203. [B203 correctness and consumer review](batch-203-independent.md)

The timed section begins after preparation, encryption, and request hashing. It includes the complete encrypted projection, residual and RMS, trained SwiGLU/W2, and final residual addition. Required ordinary copies, scratch, allocator behavior and the existing operation-trace bookkeeping occur within the section. Decoding, gate verification and hashes follow it. The same native control and candidate paths are used across all blocks. The declared comparator is composed P15. The delayed shared B177 schedule is a separate measured comparator with a different projection and has no paired B206 result. The run uses one process with alternating order and does not provide per-deployment RSS.

## Isolation decision

The launched child closed normally and the observer completed with 90 process observations. The maximum observed gap was 2.106420187 s, below the five-second limit. The actual launch through exit took 180.367599167 s within the 300-second reservation. The reservation itself ended before the acknowledged coordination deadline. I checked the process identity and the campaign-relative monotonic sample order against the observer's wall-clock interval; the audit uses each monotonic clock only relative to its own origin. [Predeclared execution](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/expected.json) · [Observer record](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/observer.json)

Four consecutive observations, indices 16 through 19, flagged `mediaanalysisd` at process CPU values 88.4%, 98.6%, 95.4%, and 99.0%, all above the generic 85% rule. The first two observation intervals are between timed spans. The last two overlap the compact holdout in block 1. No flagged process was observed during block 4. Sample overlap establishes the isolation violation and does not quantify its effect on either arm. The protocol disqualifies the entire attempt. Successful execution and numerical checks remain valid. The one allowed start is spent. [Archived decision](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/summary.json)

## Diagnostic timing and measured serialization

Each entry below compares the sum of both timed packets for compact against the sum for the same key draw's composed arm. Differences are compact minus composed, in seconds.

| Key draw | First arm | Wall ratio | Wall difference | CPU ratio | CPU difference |
| --- | --- | ---: | ---: | ---: | ---: |
| 1 | Composed | 0.885175 | −1.232659 | 0.883951 | −1.248871 |
| 2 | Compact | 0.899546 | −1.098459 | 0.900266 | −1.091505 |
| 3 | Composed | 0.907539 | −0.994988 | 0.907859 | −0.993657 |
| 4 | Compact | 1.012001 | +0.116976 | 1.009341 | +0.091326 |

The diagnostic paired medians are `0.903542539` wall and `0.904062454` process CPU, with median differences `−1.046723812 s` and `−1.042581 s`. The composed-first ratios have medians `0.896357` wall and `0.895905` CPU. The compact-first ratios have medians `0.955774` wall and `0.954803` CPU. These are descriptive summaries of two blocks each. The compact arm was slower for both endpoints in draw four, so both practical conditions miss even on the diagnostic observations. Observed timed allocation sums had median paired ratio `0.9592538` and median change `−40,977,216 B`. The eight timed packets per arm observed three GC cycles for composed and two for compact.

The native serialized bank remains 1,624,303,966 B for composed and 1,459,672,030 B for compact on all four draws. Compact saves 164,631,936 serialized key bytes and 3,145,824 request bytes. Both replies are 524,606 B. The recorded prepared-public coefficient geometry increases by 21,495,808 B. These findings separate serialization, prepared operands, and online allocation. The campaign supplies sampled correctness and actual serialized storage evidence. Eligible performance, actual deployment residency, uniform precision and joint evaluation-key security remain open.
