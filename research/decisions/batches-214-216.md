# Decisions and handoffs from Batches 214–216

| Sender → recipient | Evidence | Decision |
| --- | --- | --- |
| Discovery → Verification | On the same prepared BGV inputs, early lowering gives 654 wrong field values out of 768 at both readouts. Late lowering gives zero. Centered-wrap checks locate the cause before relinearization. An independent support witness still fails with perfect gain and bounded final remainders. [B214](../batches/214-delayed-coefficient-fold.md) | Retain late lowering for the prepared receiver. Close the full-stock-support guarantee at this Q0. Charge the two-limb product and all earlier lookup error in any successor. |
| Optimization → Integration | B215 uses four instead of seven relinearized products in the scalar P8 inverse. It preserves all seven rescales, the existing bank and the sampled trained output bit for bit. The reviewer caught a stale checkpoint digest, and the corrected same-donor replay passes. [B215](../batches/215-common-rms-square.md) | Keep the exact experimental rewrite and the stock comparator. Time both at the same scalar P8 deployment before assigning a throughput gain. |
| Discovery → Optimization | B216's clean CRT operation separates all catalog sizes. Four is largest in the nominal value-only unit box. Eight produces a concrete wrong residue, and the independent four-query amplitude-two witness fails. [B216](../batches/216-query-crt-head-fold.md) | Use the four-query shape as the next exact-to-native boundary. Require a real protected B157 input lineage, priced coefficient maps and an encrypted consumer before comparing with B168. |

The late receiver and query factors use known coefficient and CRT
mechanisms. This batch establishes a prepared native precision
advantage, an exact CKKS work reduction and a finite packing limit.
Uniform decoded precision, protected gain assembly, joint key
security and the complete AI pipeline comparison remain open.
[Independent review](../reviews/batches-214-216-independent.md) ·
[Verification](../reviews/batches-214-216-verification.md) ·
[Continuation](../continuation.md)
