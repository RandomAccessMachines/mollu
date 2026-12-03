# Batch 243 · Prepared plans preserve the fresh-client advantage

Early-drop packed BGV won all twelve paired CPU blocks against
packed standard CKKS with fresh client setup charged on every timed
request. The paired median wall ratio was **0.860726**, a **13.93%**
reduction. The two schemes returned all ten integer scores from
each of 512 encrypted queries, with the BGV arm exact before score
rounding. The BGV frame pair used **434,176 fewer bytes (5.99%)**.
Both schemes used one preloaded public plan and one serial evaluator
workspace. [Frozen contract](243-fresh-client-transaction-spec.md) ·
[Observed receipt and summary](../../benchmarks/batch-243-fresh-client-transaction/2382cff9-7462-4a77-a6bc-368fbcfae2d2) ·
[Independent review](../reviews/batch-243-independent.md)

| First request, 512 queries | Median wall | Median CPU | Median client setup, included | Request + reply | Median allocation |
| --- | ---: | ---: | ---: | ---: | ---: |
| Packed standard CKKS | 47.846 ms | 47.920 ms | 0.238 ms | 7,243,840 B | 43,414,800 B |
| Early-drop packed BGV | 41.333 ms | 41.342 ms | 0.219 ms | 6,809,664 B | 40,056,928 B |

The primary ratios use the sum of two first requests within each
independent block. Wall ratios range from 0.853340 to 0.896455. The
paired median process CPU ratio is 0.861698. The median difference
for two requests is −13.390 ms wall and −13.288 ms CPU. Standard-first
and BGV-first wall medians are 0.862045 and 0.859940. The largest
stage differences are input encoding plus encryption (20.394 vs
17.242 ms) and the first encrypted layer (13.321 vs 10.083 ms).
Transaction allocation records cumulative allocated bytes. Peak live
memory and actual network transfer remain open.

Seventy-two fresh client contexts passed, comprising 24 warmups and
48 timed requests. Within each arm the 24 timed requests used distinct
symmetric keys. Both plan digests match B242 before and after the
campaign. The measured span starts before key, encryptor, decryptor
and both private encoder constructors and ends after the ten rounded
scores are in memory. Two ciphertexts make up each actual reply. The
standard arm's maximum hidden, score and complex-paired error was
`8.368e-5`, `0.083891` and `0.086453`, respectively, under the 0.25
gate. The BGV diagnostics are all exact. The hidden phase stays in
out-of-band test code. Its decrypt-and-check, frame hashes and local
distinct-key checks sit outside the measurement.

## Public preparation and scope

One-time public preparation took 5.031 ms for standard CKKS and
17.520 ms for early-drop BGV in this process. Adding those single
observations to every paired first request gives a descriptive
median ratio of 1.110400 and zero BGV wins out of 24. Adding it once
to the pair of requests in each block gives a descriptive median of
0.991086 with eight BGV wins out of twelve. The repeated reuse clock
and these preparation sensitivities answer separate deployment
questions. Both frameworks already have the request parameter and
frame descriptors available. Network transfer of those descriptors
and cold process startup require separate measurements.

B243 keeps the phase identities, Q chains, centered width-eight reply
contract and error gates from B240–242. It measures **where** the
earlier BGV setup penalty sits. Roughly 0.2 ms is attributable to
the fresh-client boundary in each profile. The larger initialization
cost is charged once to the public plan. Matched cryptographic
security, uniform precision, representative model scaling, and
protected Transformer throughput remain open. The next comparisons
press the CKKS parameter control and test a separate packing transfer
to the prepared Stories receiver.
[B240 accuracy and phase qualification](240-bgv-early-drop.md) ·
[B241 ordinary-LWE screen](../reviews/batch-241-lwe-screen.md) ·
[B242 ownership preflight](242-fresh-client-plan.md)

## Reproduction

Clean compiled source `5f0321af6f2e4b818c6a1d97757f2e76edf1f608`.
Binary SHA-256 `f5b6cbbfe3c5a13576957a79563f247b48ef48bb73d1379f7dbacdbe1074a6a6`.
Campaign SHA-256 `8515c7f6f0408cbf8b841b1d762e65d2c9fd447c8865079dada4af4f351c408d`.
The first launch passed on Apple M1 Max, macOS ARM64, Go 1.25.2
and Lattigo v6.2.0, with GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=2200MiB. The Prune hold covered neighboring work.
The observer bound process, executable, source, command, elapsed
window, every timed sample and output through five snapshots with
zero sampled competitors and a maximum gap of 2.100 seconds.
The observed launch-to-exit interval was 4.342 seconds.

```sh
bundle=benchmarks/batch-243-fresh-client-transaction/2382cff9-7462-4a77-a6bc-368fbcfae2d2
python3.12 -B -m experiments.replay_b239_classifier_transaction "$bundle" --verify-summary
python3.12 -B -m experiments.replay_b242_fresh_client --verify --require-pass
```

For a new native measurement, use `observe_cpu_window prepare` and
`run` with `--mode classifier-fresh-client` on the pinned worktree,
and bind a fresh exclusive resource reservation with the coordinated
hold. The exact preparation and invocation are archived in
[`expected.json`](../../benchmarks/batch-243-fresh-client-transaction/2382cff9-7462-4a77-a6bc-368fbcfae2d2/expected.json).
