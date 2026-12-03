# Batch 206 · Complete first-block timing was disqualified

The compact P8 path and composed P15 control passed every native numerical and metadata check in four independent key blocks. The compact bank again saved **164,631,936 serialized bytes (10.14%)**. Four sampled observations of a competing process disqualify the timing. The diagnostic median paired ratios were **0.903543 wall** and **0.904062 process CPU**. Three blocks favored compact and the fourth favored composed, missing the all-block part of the frozen practical criterion. The one-start budget is spent. [Frozen protocol](206-paired-consumer-rms-spec.md) · [Bound raw campaign](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/campaign.json) · [Summary](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/summary.json)

## Correctness and provisioning

Both arms ran the full trained B203 first block from the six independently encrypted projected operands and skip. The control used composed B177 P15 and retained its all-head inverse gate. The compact arm used the unchanged P8 factors and consumer-specific B203 inverse and post-gamma guards. Each block issued one fresh shared ternary coefficient secret and actual Q/P keys for both bases, with matching digests for the six compatible low Galois keys. The two 32-pair packets and disjoint warmup each passed in every arm. This is 24 evaluations including warmups and 16 online timings. Four independent secrets are the statistical units.

| Maximum or per-deployment quantity | Composed P15 | Compact P8 |
| --- | ---: | ---: |
| Required inverse complex error, all heads or head zero respectively | 4.405e-5 | 8.225e-5 |
| Inactive post-gamma magnitude | 3.728e-6 | 2.904e-6 |
| Inactive normalized magnitude | 1.123e-5 | 1.184e-5 |
| Fitted layer complex error | 4.323e-4 | 4.681e-4 |
| Serialized evaluation bank | 1,624,303,966 B | 1,459,672,030 B |
| Serialized six-ciphertext request | 54,529,428 B | 51,383,604 B |
| Serialized Q0 reply | 524,606 B | 524,606 B |
| Prepared public coefficient storage | 166,199,296 B | 187,695,104 B |

Compact reaches inactive inverse magnitude 4.58948 under the cap of 8. Its worst inactive inverse error to the P15 reference remains 0.00284633, consistent with the B202 rejection under the earlier all-head inverse gate. The preserved energy, post-gamma, normalized, affine, fitted layer and original-model gates concern the declared trained release. Both return at Q0 and scale 2^34. Prepared storage and key serialization remain separate from actual residency. Joint security and uniform decoded precision remain open. [B203 qualified contract](203-consumer-rms.md) · [B202 original guard miss](202-factored-rms.md)

## Diagnostic timings and observation

The measured spans include the complete encrypted first-block operations, ordinary allocations and copies, level handling, library tracing, the process-clock reads and natural GC. Public preparation, issuance, serialization/fingerprints and trusted diagnostics sit outside the online boundary. Both arms use the same single-process driver and timing policy. The table gives the sum of the two fixed packets in seconds for each block. Per-packet times, allocation volumes and GC deltas remain in the raw record.

| Block and first arm | Wall P15 | Wall P8 | Wall ratio | CPU P15 | CPU P8 | CPU ratio |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 · P15 | 10.7351 | 9.5024 | 0.885175 | 10.7616 | 9.5127 | 0.883951 |
| 2 · P8 | 10.9349 | 9.8365 | 0.899546 | 10.9442 | 9.8526 | 0.900266 |
| 3 · P15 | 10.7612 | 9.7662 | 0.907539 | 10.7841 | 9.7904 | 0.907859 |
| 4 · P8 | 9.7468 | 9.8638 | 1.012001 | 9.7770 | 9.8683 | 1.009341 |

The descriptive paired median differences are −1.046724 s wall and −1.042581 s CPU per two-packet block. Control-first median ratios are 0.896357 wall and 0.895905 CPU. Compact-first medians are 0.955774 and 0.954803. The ranges run from 0.885175 to 1.012001 wall and 0.883951 to 1.009341 CPU. Median online allocation volume per timed packet is 502,833,592 B for composed and 482,465,332 B for compact. These allocations are separate from live and peak memory.

The launched process exited normally after 180.367599 s within the acknowledged 300-second allocator window. The 90 observer snapshots bracketed the exact process; their maximum recorded gap was 2.106421 s. Snapshot indices 16–19 sampled `mediaanalysisd` at 88.4%, 98.6%, 95.4% and 99.0% CPU. The first two observation intervals intersected no timed span. Indices 18 and 19 intersected only block 1 compact holdout B, by 47.028 and 46.201 ms. The record establishes sampled coexistence. Effects on any particular packet remain unresolved. The frozen rule disqualifies the whole run, and the fourth block also misses both descriptive all-block targets. [Observer record](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/observer.json)

## Reproduction and disposition

The executable source is clean worker revision `bfcfd1fd48c92b07cbbb5e52aa1d73539ed2ad8d`. Binary SHA-256 `6587a1b5bd3ec3e9310e716bb0f844135b626e9b24c6f93ec614277e2277f400`; raw campaign SHA-256 `54f3762661b864a51ec706ae4b8929b19b4262e0ff10e23eef5092790bbfae42`. The environment was Apple M1 Max macOS arm64 with Go 1.25.2, Lattigo v6.2.0, GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=4000MiB. The execution and exclusive lease are `4c75f9e1-fa2b-4829-ac18-d9a47af2ba02` and `53d7f4b5-8f70-42d2-8aab-d945d576e018`. The launch manifest binds command, environment, source/executable/input hashes, the allocator reservation, and actual child identity. The observer completion binds the execution artifacts byte-for-byte. The public fixture has deterministic cohort selection, and four secret and input draws used fresh native entropy.

```sh
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.observe_b206_consumer_rms audit \
  benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02 --verify-summary
```

The audit replays the archived evidence and returns `eligible: false`. Four focused local checks passed, including rejection of another observer UUID, modified result bytes, and short or unacknowledged windows. Independent verification recomputed the gates, key lineage, block and order statistics, and exact snapshot overlaps. Preserve compact P8's correctness and storage result. Timing remains unresolved against composed P15, and the repaired delayed B177 implementation stays a separate strong CKKS control. A future timing decision needs a newly authorized bound comparison that preserves that control and measures the same complete trained release. [Launch manifest](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/expected.json) · [Process log](../../benchmarks/batch-206-paired-consumer-rms/4c75f9e1-fa2b-4829-ac18-d9a47af2ba02/process.log)
