# Independent review of Batch 210

The separately loaded scalar P8 first block used less key storage, post-load heap, and process peak RSS than delayed P15. The eligible four-draw wall and CPU medians were 7.57% and 7.54% lower, respectively. The scalar path was slower in draw three under both metrics. Both practical timing decisions therefore miss the frozen requirement for improvement in every independent block. [Protocol](../batches/210-isolated-first-block-spec.md) · [Bound summary](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/summary.json)

## Executed comparator and pairing

The delayed P15 arm uses B177's actual shared weighted P47 tail and value inputs at Q14/scale `2^33`. It keeps the dot product at Q19 during shifts 256, 512 and 1024, then rescales once to Q18. It retains Q12 residual and the original P15/all-head inverse. The scalar P8 arm retains B209's composed projection and Q11 residual, applies the same eight constants with the copied scalar receiver metadata, and avoids the legacy factor vectors and their audit encodings. The two arms share the model, clear six-input tensor semantics, head-zero trained release and Q0/`2^34` contract. The scalar arm uses Q12 value inputs and a different ordered Q from Q11 onward, with the same one-P modulus. This compares the complete two implementations from the encrypted Q/K/V and skip boundary. It neither isolates a scalar-add timing effect nor measures from token encryption. [B177 control](../batches/177-delayed-first-layer.md) · [Worker operations](../../experiments/quantized/stories_b210_isolated_worker_test.go)

Pinned Lattigo's BSGS uses the unrotated ciphertext directly for the identity term and skips key lookup on a zero baby or giant rotation. All explicit fold shifts are nonzero. Deleting the identity Galois key from each deployment removes 29,361,392 B plus the 8 B map entry per arm. The actual receipts match that closure. Both banks have 14 Galois keys and one Q19 relinearization key. Each paired draw matches exactly five realized Q6 keys with compatible primes and caps. I checked 100 distinct material hashes across four draws, 144 unique input ciphertext hashes, and the exact input/worker/validator joins. The trusted issuer checks common secret limbs, and each evaluator child streams only its selected bank and inputs. The controller decrypts diagnostics after the workers have exited. Different Q exposures and shared-secret evaluation keys leave security equivalence unresolved. [Issuer and validator](../../experiments/quantized/stories_b210_isolated_deployment_test.go)

The ordinary qualification passed all six checks with separate worker processes and zero online timing fields. The authorized campaign passed all 24 packet checks, including eight disjoint warmups. Across the campaign the delayed/scalar maxima were `6.634889e-6`/`4.277540e-6` for the all-slot gap and `5.137299e-4`/`4.920523e-4` for the occupied fitted layer. The respective gates were `1e-5` and `2e-3`. Every output was degree one, batched NTT with the declared dimensions, level zero and planned scale `2^34`. The baseline's inverse checked every head, and the scalar arm passed head-zero accuracy and inactive-magnitude and post-gamma guard gates. These are sampled correctness results for the actual paired release. [Qualification](../../benchmarks/batch-210-isolated-qualification/qualification.json) · [Campaign](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/campaign.json)

## Bound measurement

The exact replay returned `eligible: true` for UUID `8be33bfd-f5e5-41ea-b78d-cba337cc8bc6`. The prepared source was clean `510006227e2c71cd70575fa1cf04208677a7b0b4` and the executable SHA-256 was `9641c86e231cae26d865e42d801daa50d5a0042159a71fbd75f640017de6e734`. I verified normal exit, all 25 public worker/issuer record hashes, eight serial worker PIDs and parents, the 300-second coordinated reservation `b123c950-0d98-44be-9802-9f0e181fd4c9`, and 77 successful snapshots with 75 showing the actual controller PID. Maximum observation gap was 2.109884105 s over a 153.131563875 s launch-to-exit interval. The sampled process audit recorded zero competing processes under the predeclared policy. Worker timing uses each worker's own monotonic origin, with comparable wall-clock containment under the controller. The observer supplements the cooperative reservation and samples only at its declared intervals. [Expected launch](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/expected.json) · [Observer](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/observer.json)

| Draw | First worker | Delayed/scalar wall for two packets, s | Wall ratio | CPU ratio |
| ---: | --- | ---: | ---: | ---: |
| 1 | Delayed | 10.573 / 9.806 | 0.927455 | 0.927469 |
| 2 | Scalar | 10.658 / 9.806 | 0.920093 | 0.920686 |
| 3 | Delayed | 9.626 / 9.786 | 1.016650 | 1.017822 |
| 4 | Scalar | 10.688 / 9.845 | 0.921106 | 0.921761 |

The median differences were −805.106 ms wall and −802.049 ms CPU per two packets. The descriptive wall quartiles were `0.920852` and `0.949754`, and CPU quartiles were `0.921493` and `0.950057`. Delayed-first and scalar-first median wall ratios were `0.972053` and `0.920599`, and CPU ratios were `0.972645` and `0.921224`. The independent unit is a realized key draw. Each order stratum has two draws, and the two packet times within a draw are within-block repetitions. The data show a faster delayed baseline in draw three while scalar times remain close to those in the other draws. The evidence does not identify a cause for that variation.

| Resource, bytes | Delayed P15 | Scalar P8 |
| --- | ---: | ---: |
| Loaded key coefficient payload | 1,572,864,000 | 1,430,257,664 |
| Loaded serialized key bank | 1,572,921,750 | 1,430,310,630 |
| Post-load GC heap median | 1,584,310,064 | 1,441,692,584 |
| Process peak RSS through last online endpoint, median | 3,394,273,280 | 3,151,388,672 |
| Process peak RSS through completion, median | 3,397,468,160 | 3,154,583,552 |
| Prepared public coefficients | 166,199,296 | 165,675,008 |

The key wire is 9.07% smaller and post-load heap median is 9.00% smaller. The complete process high-water mark fell 242,884,608 B at the median, or 7.15%. This high-water mark includes preparation, warmup and earlier diagnostic exports. It is distinct from key residency and incremental online scratch. Process allocation over the two online packets fell a median 150,068,704 B and the paired allocation ratio median was `0.870261`. All timed GC deltas were zero. Fresh workers establish allocation isolation. The preissued files could be in the shared filesystem cache. Worker load and public preparation are outside the online times, and issuer wall time combines its own preparation, encryption and writing, with common keys generated by the issuer's first arm. [Exact measurements](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/summary.json)

I used the archive audit and a separate standard-library script to recompute the clocks, schedule, gates, key unions, paired deltas and memory tables. In-memory changes to the run UUID and a stale timestamp were rejected. Removing four adjacent snapshots and recomputing the observation hash still failed the sampling-gap check. An injected 99% CPU `mediaanalysisd` observation with a valid observation hash made the otherwise complete campaign ineligible. The initial observer used required `failure` fields even on successful Go samples, which omit them. The correction in `d6d4049` was in place before the timed campaign. I did not rerun either native comparison.

```sh
python3 -B -m experiments.observe_b210_isolated_first_block audit \
  benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6 \
  --verify-summary
```
