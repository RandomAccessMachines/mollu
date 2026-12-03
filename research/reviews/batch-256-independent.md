# Independent review of Batch 256

The first eligible campaign closes the frozen test. The sparse outer descriptor reduced the paired median cold-plan wall time by **3.2465%** against the same BGV computation with the stock outer descriptor. It won **10 of 12** blocks. Both latency requirements were missed. Packed standard CKKS had the lowest observed complete-transaction latency in this campaign. The two BGV arms still moved **434,176 fewer bytes per 512-query transaction**, a **5.99%** reduction. [Frozen specification](../batches/256-outer-rlwe-cold-spec.md) · [Campaign bundle](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8)

## Execution and admission

I matched the original campaign SHA-256 `492787e4ec5fee44c9ed041744662383e0db148c2739ac9c148cd5b6f8d29371`, observer `73e73fea9d31c4aa5e7d54c41d276c77b9b284199997507883ba2cd69ba65eb7` and expected manifest `e9193d36d04b911631b89146990e018fd10e6a99339fd6af2c0e62ed048cc3fc`. Clean measured revision `29591d7a650e8fbe1934dea3f8bad260ade3f0ff` adds a Python test import-discovery fix to the independently reviewed preparation. The actual retained executable matched the accuracy-only pilot, SHA-256 `5fd7347f56e8bbe984b53edc2b23a6b0fb1f80f22b83f376a4bb4f2effddbb94`. The actual plan and driver SHA-256 values were `be121805d3b2727c8a8e6ef12a9a91642246a8c210af0ced09ce8376f23be16e` and `61e0c99b1fdbc007eef55f64066658b7ba203b55e0ac3d7213960cbc0a19d0ec`. I checked the overlay definition, configuration, prepared record, model, cohort and joint-basis digests, and the completion binding of campaign, log and observation bytes. [Launch manifest](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/expected.json)

The 45-second reservation fits inside the acknowledged 180-second Prune hold. Its recorded host and coordination deadline matched the original hold, SHA-256 `acfb0371ae0423af9107463d20445de5f55e7c121495ab64cfcc32cab88268b2`. The macOS clock binding and three live observations match the runner PID and parent. The launch-to-exit span was 4.997200438 seconds, with normal exit and five parsed snapshots including the prelaunch and terminal observations. I recomputed the maximum observation gap as 2.097029041 seconds under the five-second ceiling. No competing process was sampled. Eligibility follows the recorded reservation and sampled observations. CPU activity between snapshots is unobserved. [Prune hold](../../benchmarks/batch-256-outer-rlwe-cold/prune-hold.json) · [Observer](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/observer.json)

B and C both use B251 reply reuse. B is the stock outer BGV path used by B253's C arm. The 24 C transactions each constructed the B255 outer descriptor once, and the 48 controls reported zero calls. All 72 serial transactions constructed fresh plans and clients. Their fresh-client ordinals, distinct-secret checks and distinct request and reply hashes passed. Every arm used confirmation0 then confirmation1 in each block. The native gate accepted all 368,640 rounded scores. A's maximum hidden and paired complex errors were `8.45677e-5` and `0.02216741`. Both BGV arms reported zero hidden and score error. Each sample retained the expected Q and P, degree-four level-zero reply, scale, public plan digest, wire split and zero evaluation-key bytes. The archive validation checks the retained native diagnostic summaries. [Raw campaign](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/campaign.json)

## Independent paired calculation

I summed the two complete wall times within each arm and block, formed exact rational ratios from integer nanoseconds, then took the median over 12 blocks. The six permutations repeat twice. Each arm holds each of the three positions four times, and each pair runs in either relative order six times.

| Block | Order | C/B wall | C/A wall | B/A wall |
| ---: | --- | ---: | ---: | ---: |
| 1 | ABC | 0.940486 | 0.965711 | 1.026821 |
| 2 | BCA | 0.999105 | 1.078964 | 1.079930 |
| 3 | CAB | 0.967106 | 1.063186 | 1.099348 |
| 4 | ACB | 0.982652 | 1.068604 | 1.087470 |
| 5 | CBA | 0.969342 | 1.064107 | 1.097762 |
| 6 | BAC | 0.964740 | 1.045888 | 1.084113 |
| 7 | ABC | 0.964311 | 1.042677 | 1.081266 |
| 8 | BCA | 1.003731 | 1.032383 | 1.028546 |
| 9 | CAB | 1.016499 | 1.090908 | 1.073202 |
| 10 | ACB | 0.956709 | 1.047308 | 1.094698 |
| 11 | CBA | 0.967963 | 1.057974 | 1.092991 |
| 12 | BAC | 0.931650 | 1.043202 | 1.119736 |

| Contrast | Median wall ratio | Wall interquartile interval | Median CPU ratio | Faster blocks | Median wall difference per block |
| --- | ---: | ---: | ---: | ---: | ---: |
| C/B | 0.967535 | 0.962411–0.986765 | 0.965902 | 10/12 | −3.618021 ms |
| C/A | 1.052641 | 1.043070–1.065231 | 1.048450 | 1/12 | +5.399730 ms |
| B/A | 1.085792 | 1.078248–1.095464 | 1.085248 | 0/12 | +8.743021 ms |

C/B was 0.968652 with C first and 0.964526 with B first. Its two losses are blocks 8 and 9 above, zero-based draw IDs 7 and 8. C/A was 1.063646 with C first and 1.044545 with A first. B/A was 1.088552 with B first and 1.084368 with A first. Both requested promotion contrasts fail the `≤0.95` median and strict every-block win tests. C/B meets equal wire, and C/A meets lower wire. The one-process design permits carryover through shared runtime and cache state. [Bound summary](../../benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8/summary.json)

## Measured boundary and decision scope

| Arm | Median complete wall | Median public setup | Median input parameters | Median allocated bytes | Wire per transaction |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 51.182688 ms | 2.923584 ms | 1.576834 ms | 47,674,084 | 7,243,840 B |
| B | 55.771980 ms | 14.111708 ms | 12.511021 ms | 53,629,488 | 6,809,664 B |
| C | 53.920479 ms | 12.163563 ms | 10.800146 ms | 51,963,432 | 6,809,664 B |

The original model, cohort data and authenticated raw joint-basis bytes were available before timing. Each BGV transaction charged fresh parsing and validation of that basis, fresh public and private construction, encryption, both layers, framed return and full score release. The 14 ordered durations summed to the complete wall time for every sample. The input-parameter boundary includes the outer Q setup, small BGV message-ring construction, projection setup and inverse-T scalars. Its paired two-transaction reduction was 4.180021 ms. It identifies a combined stage difference. The individual constructor costs were unmeasured. C allocated 1,666,056 fewer cumulative bytes per request at the median. Live and peak memory were unmeasured.

Subtracting the measured public setup span within each sample yields descriptive client-through-release ratios of 1.009961 for C/B and 0.874203 for C/A. Those slices share the full campaign's process state. The frozen primary endpoint charges public setup. B255 remains a qualified construction change at the fixed BGV parameters, and this campaign quantifies its modest cold-plan effect. For the measured first-transaction latency, the ranking favors A. For wire, B and C are tied and use fewer bytes than A. The comparison supplies no new cross-scheme security equivalence, process-cold endpoint, loaded-service ranking, universal precision bound or deployment cost model. [B255 correctness evidence](../batches/255-sparse-outer-rlwe.md)

The official archive replay passed. I also used a separate standard-library calculation on the original files and compared its exact paired results and eligibility checks to the archive.

```sh
B256_ARCHIVE=benchmarks/batch-256-outer-rlwe-cold/5ebb80ca-8bd1-4274-bd83-7384b925a6f8
python3.12 -B -m experiments.replay_b256_outer_rlwe_cold \
  "$B256_ARCHIVE" --verify-summary --require-eligible
```
