# Independent review of Batch 243

Early-drop packed BGV meets the frozen fresh-client speed and wire criteria against the B242 packed standard CKKS control. On preloaded public plans and warmed server workspaces, the median paired wall ratio is **0.860726064** and every one of the twelve paired blocks favors BGV. Each timed request includes a newly sampled symmetric key, encryption and decryption contexts, both private codecs, and complete release. The tight whole-transaction wire is **6,809,664 B** against **7,243,840 B**. Preparing a previously unbuilt public plan is a separate cost and changes the result at the one-request sensitivity boundary.

## Verified execution

The first started attempt `2382cff9-7462-4a77-a6bc-368fbcfae2d2` completed under clean source `5f0321af6f2e4b818c6a1d97757f2e76edf1f608`. I checked the exact bound campaign SHA-256 `8515c7f6f0408cbf8b841b1d762e65d2c9fd447c8865079dada4af4f351c408d`, executable SHA-256 `f5b6cbbfe3c5a13576957a79563f247b48ef48bb73d1379f7dbacdbe1074a6a6`, and expected manifest SHA-256 `1500879459819e39d643095276b0301d54c8dd60bfe42d0bee68bf2ebb46670e`. The bound runner PID, parent PID, program image, clock origin and artifact hashes all join to this actual launch. The 65-second CPU lease and Prune acknowledgment cover both preflight and execution. There were five process snapshots with three live PID witnesses, a maximum gap of 2.099525937 seconds, normal exit zero and no sampled competing processes. The launch-to-exit interval was 4.342079770 seconds. The existing wrapper verifies the evidence and reports complete, correct, bound, reserved and timing-eligible execution. The observer's conclusion is sampled under the declared interference policy.

The twelve prospective blocks alternate BC and CB. The one separate extrema warmup and two held-out inputs in each arm and block each create a fresh context. The native checks confirm 72 distinct-in-profile client keys, one ordinal sequence, and 144 distinct request and reply hashes. Key digests are local to the diagnostics and are absent from the archived wire or receipts. The server has two prepared scheme-specific plans and one shared serial workspace per plan. Both public digests match the actual B242 fingerprints before and after all calls. BGV and standard CKKS keep exactly their earlier three-prime bases and no P or evaluation-key material. The 24 warmups and 48 timed observations all pass. Early BGV has exact hidden and final releases. Standard CKKS has maximum hidden error 0.000083676, maximum scalar score error 0.083890479 and maximum paired-complex score error 0.086452306 under the 0.25 gate. Every released integer score matches. These are distinct fresh-client draws with only twelve paired order blocks for the timing statistic.

The implementation includes the actual Lattigo secret-key generation, contexts and both private codec constructors and first uses in the timed client setup/transaction. It uses one real open in each frame direction, both native evaluation stages, packing, final decryption, complex/coset decoding, and integer release inside the clock. It passes the hidden output only to a trusted in-process post-timer checker and exposes just the two-object reply at the intended application boundary. Public preparation, validation and hashing sit outside. B242's repeat and extra frame restores are excluded from this path. Every stage duration sums to the full timer, and the maximum discrepancy against recorded wall timestamp differences is 1,083 ns. Process CPU is bracketed around the same measured work. This is neither a cold new server process nor a network test.

## Statistics and setup sensitivity

| Actual transaction and setup | B · Packed standard CKKS | C · Early-drop packed BGV |
|---|---:|---:|
| Median first-request wall, ms | 47.845562 | 41.332751 |
| Median first-request process CPU, ms | 47.919500 | 41.341500 |
| Median fresh-client setup within timer, ms | 0.237604 | 0.218917 |
| Public preparation once per profile, ms | 5.031375 | 17.519916 |
| Public preparation allocation delta, B | 4,281,136 | 14,917,864 |
| Median transaction allocation delta, B | 43,414,800 | 40,056,928 |
| Tight request / reply, B | 6,946,848 / 296,992 | 6,553,632 / 256,032 |
| Total actual wire over 24 timed requests, B | 173,852,160 | 163,431,936 |

The medians come from the raw timings. I separately recomputed the primary paired ratios by adding both first-request timings in each block before dividing, then taking the median. Per-block ratios follow the accepted execution order.

| Zero-based block | First arm | C/B wall | C/B CPU |
|---:|---|---:|---:|
| 0 | B | 0.8812615 | 0.8800145 |
| 1 | C | 0.8709227 | 0.8710267 |
| 2 | B | 0.8643137 | 0.8641709 |
| 3 | C | 0.8964551 | 0.8953280 |
| 4 | B | 0.8597773 | 0.8596295 |
| 5 | C | 0.8535711 | 0.8537816 |
| 6 | B | 0.8559395 | 0.8559695 |
| 7 | C | 0.8537429 | 0.8544169 |
| 8 | B | 0.8533405 | 0.8531415 |
| 9 | C | 0.8582059 | 0.8582038 |
| 10 | B | 0.8758826 | 0.8756669 |
| 11 | C | 0.8616748 | 0.8637657 |

Median C/B process CPU is 0.861697595 and the paired median wall differences are −13.390437 ms per two requests and −13.288 ms on process CPU. Wall quartiles are 0.855390387, 0.860726064 and 0.872162663. The range is 0.853340480 to 0.896455066. Wall medians by first arm are 0.862045485 with B first and 0.859940381 with C first. The 434,176 B complete saving per transaction is 5.99373%, verified from the exact emitted lengths and unsigned bit widths. The two scheme-specific profiles keep the distinct security and precision assumptions of B241 and its ordinary-LWE addendum. No concrete security matching or uniform accuracy follows.

On the timed prepared-server boundary, the main observed C/B stage differences are input preparation/encryption (17.242 ms versus 20.394 ms) and the first native layer (10.083 ms versus 13.321 ms), with less than 0.02 ms difference in the launch's median fresh-client setups. This is observed stage association across complete profiles, and the sum of per-stage medians is not the paired whole ratio. Public preparation uses a larger one-time allocation and wall cost for early BGV. Adding one such measured cost per profile to each of the 24 paired single requests changes the descriptive median C/B ratio to **1.110399622** and the median difference to **+5.8234575 ms**, with C slower for every pair. The same one measured public setup per scheme is reused in that calculation. It is a sensitivity check, not measured cold-start timings or a fresh uncertainty sample. Allocation figures measure churn, not residency.

```sh
python3.12 -B -m experiments.replay_b239_classifier_transaction \
  .check/b243/attempts/2382cff9-7462-4a77-a6bc-368fbcfae2d2 --verify-summary
```

The bundle replay was executed against the clean author worktree with the exact retained evidence paths. The archived compact replay SHA-256 is `bf9db94aed1089507312f1c25b613b2748b2472c5708016bfde85737aa547088`.
