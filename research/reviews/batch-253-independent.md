# Independent review of Batch 253

## Pilot and launch contract

The frozen plan-cold comparison is ready for a coordinated CPU window. Protocol `f8a9fe7` uses all six arm permutations twice, 12 blocks and two fixed confirmation cohorts in order under each arm. I checked that every arm occupies each ordinal position four times and each pair is ordered each way six times. The 72 requests build 72 fresh plans and fresh client contexts in one serial process. The paired analysis uses each block's sum of two request times. Process launch, filesystem cold start and enforced cache eviction are outside this boundary.

The retained accuracy-only pilot was compiled at `3735d79497c017a530b79d0fa441ecccb585abcd`. Its raw SHA-256 is `17984f9b177caec4dcab0969d67eb4741def8040a21adfacd48a84893b829250`. I matched the final preparation receipt at clean `cc36a33eeaea8e62a6ebaa06da4f5799b13e83c7`. Relative to the pilot source the additions are the pilot evidence, Python regression file and report. The pilot and final preparation have the identical executable SHA-256 `9ac2cec5165d085a66432ceac77e493b4c905e0efae3dc6e9224bb0209e01529` and overlay content SHA-256 `710953dbf1c619d4a947e9bfccdc405fb9e98c152a92eac91814d994eafa055c`. I regenerated the overlay from the pinned adapters and matched both actual final overlay files to the receipt. The final definition points to the fresh build directory, and the `-overlay` flag appears in the compiled command. The final prepared-manifest SHA-256 is `094d9b3a980b82fef6e46fb045427a5d0ab7916a3f5d812d49130e49f45c7386`.

## Clock and correctness boundary

Before measurements all arms share the parsed original model and confirmation cases. The single supplied BGV joint-basis artifact is read and authenticated once into immutable bytes. In every B and C sample the native plan constructor reads those cached bytes, unmarshals a fresh artifact and validates its model identity, modulus and geometry. The timed worker then builds both layers from the required public weights and builds transport and reply layouts. A uses its own original-model preparation. `b242Profiles` selects parameter literals without building native rings. The timed clock begins before the first worker, codec and projection constructor. All three arms charge client key generation, cryptographic and codec binding, input encoding and encryption, request packing and open, both encrypted classifier layers, reply combination, reply packing, reply open, and the ten rounded score releases for every query. There is no prebuilt public evaluator or client state in a timed sample.

The C overlay selects B251's compatible level-zero reply descriptor only at the intended constructor site. That descriptor's fresh Q0 construction is charged. C binds the same private BGV encoder to request issuance and coefficient-domain reply decode, with independent response residue storage. The B251 reply guard checks the actual batching, NTT, Montgomery, Q0 and modular-scale contract. C generates its own secret and encodes its own request before evaluation. A and B keep the original separate encoder bindings. B and C preserve the same exact BGV evaluator and frame layout. Their per-sample scope admits constructor order differences inside private setup, so the contrast measures the whole replacement rather than the isolated cost of a specific ring or encoder constructor.

The sample stops after all rounded scores are formed. Hidden diagnostics, comparison of decoded and released scores, immutable public-plan digest, ephemeral key identity and request/reply hashes follow the stop. They can affect later process state under the shared serial runtime. Whole-operation wall time uses the runner's internal monotonic duration. Process CPU, cumulative allocated bytes and GC deltas are separate observations. The common clock has 14 ordered boundaries and the validator requires the public subspan and all stages to sum to the complete transaction. It also requires serial timestamps inside the actual runner's lifetime.

All six pilot requests passed, covering 30,720 released scores. C alone reported a shared private encoder in both of its complete issuances. Both BGV arms had zero hidden and score error, no wrong rounded scores, and exact `6,553,632 + 256,032 = 6,809,664` B totals. A had maximum hidden error `6.7382141277e-5` and maximum paired complex score error `0.0145701542635` under the 0.25 gate, with zero wrong rounded scores and `6,946,848 + 296,992 = 7,243,840` B totals. Reply shapes and scales, keyless evaluation, per-request material hashes and all source fixtures matched. The pilot has no sample timing fields.

## Admission for the measured attempt

The existing wrapper validates fresh source identity, executable bytes and both compiled overlay files before launch. It opens a fresh UUID-specific attempt and creates a manifest that fixes the protocol, exact command and environment, artifact identity and reservation. The runner records the manifest and executable hashes, PID and parent PID, ordered sample timestamps and status. The completion binds raw bytes, log bytes and observation data. Eligibility still requires actual launch coverage, a live matching process sample, normal exit, complete passing numerical results and no observed competing process in a valid coordinated reservation. Sampled absence of competing work leaves gaps between checks. The pilot does not establish eligibility or timing. Target interpretation remains the frozen paired median ratio `≤0.95`, improvement in every block and the corresponding equal or lower wire requirement. The comparison does not establish matched cross-scheme security.

I replayed the retained pilot with its executable and ran the three focused synthetic tests for source/overlay binding, clock/order validation and interference rejection. All passed. No new build or timed launch was performed during this review.

```sh
python3.12 -B -m experiments.replay_b253_cold_first_transaction \
  --pilot benchmarks/batch-253-cold-first-transaction-pilot-raw.json \
  --binary .check/b253-pilot-final/prepare/quantized.test --verify-summary
python3.12 -B -m unittest experiments.test_b253_cold_first_transaction
```

## Eligible result

The first plan-cold campaign was eligible and closes the frozen question. Revised BGV was 4.1446% faster than original BGV by the paired wall median and faster in 11 of 12 blocks. It missed the 5% threshold and the every-block requirement. Against standard CKKS, both BGV versions used 434,176 fewer wire bytes per 512-query request. Revised BGV was 8.1154% slower by the paired cold wall median, and original BGV was 13.1361% slower. All 72 numerical and metadata checks passed.

## Bound execution

I audited attempt `572af1a9-9d83-463d-b77b-6119fb9f64bf`, raw campaign SHA-256 `37f54a39fa7d41fb8e366f028c3e67e15fac6af97c7a208745b72eb23a11326d`, observer SHA-256 `340cde0a3ba4dd0a33655d4c3cf2296fb8fd7c562a0213a4285fba171b874452` and expected manifest SHA-256 `a5278806158012294c8b54224abb2c3a832abe6145d7a39cab7551684ce6b1ac`. The compiled revision was clean `cc36a33eeaea8e62a6ebaa06da4f5799b13e83c7`. I matched the actual retained executable and both overlay files, the public model, both input cohorts and joint-basis bytes, and the completion digests of the stdout, campaign and process observations. The executable hash is `9ac2cec5165d085a66432ceac77e493b4c905e0efae3dc6e9224bb0209e01529`, identical to the independently reviewed pilot. The bound test process was PID 69844 with observed parent 69838. The observer used the same recorded macOS boot clock throughout.

The reservation covered 45 seconds, with scope including Mollu, Prune, builds, calibration, estimation and verification. Launch through normal exit took 4.960322187 seconds. The five parsed process snapshots include three live PID witnesses, one prelaunch snapshot and one terminal snapshot. The maximum observation gap by the protocol's start-to-next-end definition is 2.103191 seconds under its five-second ceiling. No competing process was recorded. This supports eligibility under the reservation and sampled interference rule. The observer provides no continuous CPU activity trace between samples.

The 12 orders and 72 serial timestamps match the manifest. The records carry every fresh client ordinal, the in-process check of distinct secret keys, 72 distinct request hashes and 72 distinct reply hashes. All three arms rebuilt their public plan for each cohort. All 368,640 rounded scores passed. A's largest hidden and paired complex errors were `8.5370465e-5` and `0.0241030250` under the 0.25 gate. Both BGV arms had zero hidden and score errors. Q and P integers, reply degree four and level zero, scales, material digests and frame sizes match B242. C alone used the shared per-client encoder. The B/C comparison keeps the same BGV profile. A uses its own ordered modulus and CKKS arithmetic. The result supplies no new cross-scheme security equivalence or uniform precision claim.

## Recomputed statistics

Each block-level ratio divides sums of two first-request times. I used the raw nanosecond integers and exact ratios before display rounding. All blocks remain in the analysis. The two cohorts within a block provide paired observations, and the 12 blocks are the analysis units. Single-process runtime and cache state can carry across blocks.

| Contrast | Wall ratio median | CPU ratio median | Wins | Median wall difference per block | Wire difference per request |
| --- | ---: | ---: | ---: | ---: | ---: |
| C/B | 0.958554 | 0.959428 | 11/12 | −4.803854 ms | 0 B |
| C/A | 1.081154 | 1.081491 | 1/12 | +8.333062 ms | −434,176 B |
| B/A | 1.131361 | 1.131935 | 0/12 | +13.528980 ms | −434,176 B |

| Block | Order | C/B | C/A | B/A |
| ---: | --- | ---: | ---: | ---: |
| 1 | ABC | 0.981895 | 0.982080 | 1.000189 |
| 2 | BCA | 0.953333 | 1.081815 | 1.134771 |
| 3 | CAB | 0.939727 | 1.069417 | 1.138009 |
| 4 | ACB | 0.926909 | 1.059676 | 1.143237 |
| 5 | CBA | 0.981328 | 1.102612 | 1.123592 |
| 6 | BAC | 0.947196 | 1.036303 | 1.094074 |
| 7 | ABC | 0.953302 | 1.080493 | 1.133421 |
| 8 | BCA | 0.957098 | 1.040733 | 1.087383 |
| 9 | CAB | 0.960010 | 1.096329 | 1.141997 |
| 10 | ACB | 0.968502 | 1.097318 | 1.133005 |
| 11 | CBA | 1.025645 | 1.101846 | 1.074296 |
| 12 | BAC | 0.985270 | 1.113075 | 1.129716 |

C/B quartiles are `0.951776, 0.958554, 0.981469`, with range `0.926909–1.025645`. The median ratios were 0.964256 when C preceded B and 0.955216 when B preceded C. Block 11 cost C 2.871293 ms more than B in total. C/A quartiles are `1.054940, 1.081154, 1.098450`, with range `0.982080–1.113075`. Its first-arm strata were 1.089072 with C first and 1.070084 with A first. B/A quartiles are `1.092402, 1.131361, 1.135581`, with range `1.000189–1.143237`. Its strata were 1.108833 with B first and 1.135715 with A first. All three contrasts miss the frozen practical timing criterion.

## Setup and allocation scope

| Arm | Median full wall per request | Median public setup | Median input parameters | Median reply layout | Median allocated B per request |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 51.994792 ms | 2.972208 ms | 1.596208 ms | 0.879438 ms | 47,674,176 |
| B | 57.928917 ms | 15.623188 ms | 12.584792 ms | 2.425417 ms | 54,937,652 |
| C | 56.056459 ms | 14.300625 ms | 12.716042 ms | 0.914417 ms | 53,628,744 |

The 12.716 ms C figure is the complete `input_parameters` stage. It starts with the public worker's input codec constructor and includes the physical BGV parameter set, the small message-ring parameter set, sparse root projection setup and inverse-T scalars. The joint-basis parse, prepared layers, transport descriptors and reply layout are separately clocked. The measurement locates the remaining public setup difference at this combined constructor boundary. It does not isolate the sparse projector's individual cost. The reply layout is smaller in the revised BGV arm, and its median cumulative allocations are 1,308,908 B lower than B. These allocation deltas leave live heap and RSS unmeasured.

Subtracting the explicitly charged public span within each sample gives a descriptive client-through-release comparison within this same campaign. Its paired C/A median is `0.865345`, while charging fresh public setup gives `1.081154`. Both describe this single process and should remain separate from B243's preloaded-plan measurements. The first eligible cold campaign closes B253 without replacement.

The official `experiments.replay_b253_cold_first_transaction <attempt> --verify-summary --require-eligible` passed. The independent checker is `.check/b253/independent-result.py`, with the original attempt directory as its sole argument from the project root. It checks the retained files, timestamps, gates, all block ratios and relative-order strata. I performed no additional timing run.
