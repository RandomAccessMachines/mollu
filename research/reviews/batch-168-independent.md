# Independent review of Batch 168

The explicit shared-power weighted split improved the diagnostic CPU projection cut across all four key blocks while reducing its serialized key bank. The paired median candidate/control process CPU ratio was 0.857967, a 14.20% reduction. The paired median difference was −34.354 ms. Native-first and weighted-first ratio medians were 0.853270 and 0.858545. All eight warmups and eight occupied packets passed the unchanged 2,048 scalar, Q0, scale \(2^{34}\), and `5e-4` contract. The paired timing evidence remains diagnostic because no process observer was bound to this driver.

The author worker is `cdde27f05828b57a605fb71e850451f851bab8d0`. The paired receipt digest is `d096f5998b8c80bf53d0a593d4197dd123256a6c664905fd4e74be8d318e10a2`. Independent replay verified 105 package-source digests, the binary digest, fixture and realized parameter binding, balanced block order, shared terminal key digests, and accuracy and input immutability gates. The per-block private secret and clear fixture are shared. Arm-specific high keys and separately issued ciphertexts preserve each profile's actual levels and scales.

The exact Chebyshev product-to-sum identity supports factoring P47 at 32, L31 at 16, and the three degree-15 blocks at 8. The width-eight babies share T1, T3, T5, and T7. The unchanged T16 is used in the low merge. The integer-64 lift is applied to a new T16 ciphertext value and its separate scale tag before forming T32. At each baby/giant join the intended giant-product scale matches the corresponding left term before the common rescale. The pilot codec uses the actual plaintext encoder at those coefficient scales and found `3.29145e-6` occupied scalar error attributable to codec in the clear schedule. At the lowered giant scale, pilot T32 reached maximum intermediate complex error `0.021071`, with the final projection still passing. That intermediate does not carry a separate uniform precision guarantee.

| Field | Composed | Explicit shared weighted |
| --- | ---: | ---: |
| Process CPU marginal median | 241.069 ms | 206.968 ms |
| Dot process CPU median | 75.3255 ms | 61.5135 ms |
| Tail process CPU median | 165.6335 ms | 145.1445 ms |
| Ciphertext products | 15 | 16 |
| Rescales | 16 | 15 |
| Explicit relinearizations apart from fused products | 3 | 4 |
| Public coefficient multiplications | 24 | 24 |
| Rotations | 6 | 6 |
| Integer scale lifts | 0 | 1 |
| Serialized keys | 81,795,910 B | 64,493,158 B |
| Serialized request | 8,128,470 B | 7,866,310 B |
| Serialized reply | 262,462 B | 262,462 B |
| Online allocation volume median | 56,799,428 B | 67,915,876 B |

The intended one-limb reduction survives counted serialization. The weighted online allocation volume increases. Peak residency, matched security, an optimum for polynomial evaluation, and a downstream latency improvement require separate evidence. Both pipelines spend their last Q limb budget in this cut. B170 provides a separately provisioned strong native successor controlled by the same mathematical output target.

The repository replay command `python3 -B -m experiments.replay_shared_weighted_projection` independently reconstructs the polynomial and checks the archived pilot and comparison. This review also read the author's compiled binary and recomputed the paired statistics in a separate reader. The replay does not launch a new native run. [Archive replay](../../benchmarks/batch-168-shared-weighted-replay.json)
