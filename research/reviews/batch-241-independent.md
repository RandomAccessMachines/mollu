# Independent review of Batch 241

The frozen complete classifier comparison qualifies and meets its joint criterion. For early-drop packed BGV against packed standard CKKS, the paired median wall ratio is **0.873011288**, with every independent key block below one, and the measured tight transaction is **434,176 B smaller**. The result covers the trained 512-query, two-stage classifier and ten released scores with one prepared plan reused for the timed requests. The older ten-reply BGV control remains faster and sends more bytes.

## Execution evidence

The sole started attempt was `68ff6813-6a74-4f11-a83c-c1d999a17e5d`, under clean source `3e0adc599e536b26d90309fb5ec04215ff22e032`. I matched the retained executable SHA-256 `feba5ab24e662a5667df3abbe05378f8b26b5a26bbd0109e2db193bfb2712a69`, campaign SHA-256 `8bfc0fe2878a5eeca6088322baf895b2cc146c675cbd7a569dccd3c31d4518eb`, expected manifest SHA-256 `702486f628157ae82b0a246a59fe7b7cb93df1b00be03422df69e72003b7d8bd` and stdout SHA-256 `519bc1cf2f0d28eb40fe5aec3c50b0706e142dee079cbd3ad75a19cd9d03aecf`. The actual Popen PID and parent PID agree with the Go receipt and live samples. Completion binds the exact artifact and observation bytes, including the prepared executable's unchanged hash. The 45-second allocator/Prune hold covers preflight and the actual 5.688664646-second execution. The observer parsed five snapshots with three live checks, with maximum gap 2.101852667 seconds, and found no sampled competing processes under its existing `ps` policy. It closed with normal exit zero. This gives eligible timing under the declared observed process policy and covers only the sampled process intervals.

All 36 extrema warmups and 72 timed observations pass. The case count, known public model/fixture, same confirmations, stable profile chains, measured frame lengths, nine stage seams and no evaluation-key material agree. Existing B239 A/B arms are unchanged. C executes the exact B240 B chain `[1125899906826241, 33538049, 33292289]`, the ordinary BGV three-to-two then two-to-one level drops through both trained layers, and the already checked eight-plus-two keyless monomial bundle and coefficient release. It reuses B236's original packed/open interface and native small BGV decoder. Both BGV profiles are exact on the hidden and released integer scores. The standard CKKS scores pass with maximum absolute complex-score error 0.0705793791, paired-complex error 0.0857415211, and hidden error below 0.000096347. Every actual integer-release comparison agrees. The twelve arm orders are ABC, BCA, CAB, ACB, CBA and BAC repeated twice. Each arm independently issues its symmetric key and input ciphertexts for the same clear inputs in each block.

The same timed transaction starts before feature preparation and encryption and ends after decrypt, open/center/decode and final integer release. Both tight transfers in-process, both native layers, and each real reply-combine operation are inside. Key/plan setup and trusted numerical/expected-score checks are outside. The raw stage durations sum exactly to the monotonic transaction duration at all 108 observations. The largest discrepancy against wall timestamp differences is 2,292 ns. The recorded CPU interval brackets the same online work and is tracked separately. There is no network duration or peak process residency measurement here.

## Paired comparison

| Same complete transaction | A · Late BGV, ten replies | B · Standard CKKS, two replies | C · Early BGV, two replies |
|---|---:|---:|---:|
| Request B | 6,946,848 | 6,946,848 | 6,553,632 |
| Reply B | 1,356,832 | 296,992 | 256,032 |
| Total wire B per transaction | 8,303,680 | 7,243,840 | 6,809,664 |
| Total actual wire B over 24 timed transactions | 199,288,320 | 173,852,160 | 163,431,936 |
| Median transaction wall, ms | 31.1304 | 48.3313 | 42.0654 |
| Median transaction process CPU, ms | 31.0950 | 48.3275 | 42.0860 |
| Median setup wall, ms | 12.3438 | 3.1647 | 16.1986 |
| Median timed allocation delta, B | 33,115,368 | 43,050,820 | 39,893,072 |

The wire arithmetic uses `32+65536×Σ|Q_limb|` for the 64-column request and `32+2560×K×|q0|` for a degree-four reply with `K` objects, using the exact unsigned bit widths. Consequently C/B saves 393,216 request bytes and 40,960 reply bytes per transaction, 5.99373% combined. The actual cumulative saving over the 24 timed transactions is 10,420,224 B. The disclosed ciphertext bases differ and sampled exact BGV release does not certify the supported domain over all keys.

For each block I added the two timed observations before dividing. The ratios below are paired within the same block, ordered exactly as executed. The order repeats for draws 0–5 and 6–11.

| Draw, zero-based | Order | C/B wall | C/A wall | A/B wall |
|---:|---|---:|---:|---:|
| 0 | ABC | 0.865923 | 1.385222 | 0.625114 |
| 1 | BCA | 0.869440 | 1.355289 | 0.641516 |
| 2 | CAB | 0.876370 | 1.360545 | 0.644131 |
| 3 | ACB | 0.854090 | 1.363261 | 0.626506 |
| 4 | CBA | 0.873130 | 1.374849 | 0.635073 |
| 5 | BAC | 0.888088 | 1.373227 | 0.646716 |
| 6 | ABC | 0.849027 | 1.340598 | 0.633320 |
| 7 | BCA | 0.846090 | 1.284653 | 0.658613 |
| 8 | CAB | 0.884546 | 1.285011 | 0.688357 |
| 9 | ACB | 0.872893 | 1.361336 | 0.641203 |
| 10 | CBA | 0.875840 | 1.350980 | 0.648300 |
| 11 | BAC | 0.881527 | 1.355511 | 0.650328 |

| Contrast | Median wall / CPU ratio | Median wall difference per block, ms | Median wall ratio by first arm | Wire difference per transaction, B |
|---|---:|---:|---:|---:|
| C/B | 0.873011288 / 0.873335093 | −12.390980 | C 0.874485 / B 0.867681 | −434,176 |
| C/A | 1.358028078 / 1.359473772 | +22.287625 | C 1.353134 / A 1.362298 | −1,494,016 |
| A/B | 0.642823471 / 0.643007515 | −34.529021 | A 0.637261 / B 0.647508 | +1,059,840 |

The C/B wall range is 0.846090–0.888088, with quartiles 0.862965, 0.873011 and 0.877659. Eligible C/B thus meets both latency conditions and the wire criterion. C/A favors A on latency and C on wire. A/B still favors A on latency and B on wire. The main C/B stage differences measured in this campaign are the input preparation/encryption medians, 17.707 ms versus 20.763 ms, and the first encrypted layer medians, 10.179 ms versus 13.416 ms. Second-layer and terminal durations are comparable at their displayed medians. These medians are separately computed and do not form an exact decomposition of the paired whole duration. Different modulus chains, representations and kernels prevent causal isolation of one particular change. Measured allocation churn is lower for C than B, while process residency remains unmeasured.

For the short-use boundary, adding each block's recorded setup time to its two timed transactions changes the descriptive median C/B ratio to 1.007880612 and the median difference to +0.782250 ms, with four of twelve C blocks lower. Adding the measured extrema warmup as a third transaction as well yields 0.962571807 and −5.550605 ms, with all twelve lower. Those sums answer different deployment reuse questions and leave the frozen prepared-transaction decision intact.

The B240 native coefficient checks and the registered centered decoding and phase composition statements explain the arithmetic requirements. Batch 241 establishes sampled deployment accuracy and measured timing on the three concrete profiles. It adds neither a uniform bound nor a refinement of realized Go arrays. All arms avoid evaluation-key exposure and have actual distinct ciphertext bases and response representations. Concrete security and release semantics require separate claims. The ineligible B239 archive remains the distinct CI result. No novelty claim about ordinary modulus switching or public monomial packing follows from this speed-and-wire observation.

```sh
python3.12 -B -m experiments.replay_b239_classifier_transaction \
  benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d --verify-summary
```
