# Decisions for Batches 253 and 254

| Question | Evidence | Decision |
| --- | --- | --- |
| Does encoder reuse win the first transaction with public preparation charged? | B253 passes all 72 requests in the first eligible window. Revised BGV has a paired ratio of 0.958554 against original BGV and wins 11 of 12 blocks. It misses the frozen 5% and every-block criteria. Against packed CKKS its ratio is 1.081154, with 434,176 B less wire. [Cold comparison](../batches/253-cold-first-transaction.md) | Close the frozen comparison without retiming to improve the result. Keep CKKS as the lower-latency cold-plan control and preserve the B243 BGV win with public plans preloaded. |
| Which BGV preparation could change the cold result? | The revised reply-layout stage is smaller. The separately recorded input-parameter stage remains about 12.7 ms per request. It includes the two parameter objects, sparse projection and inverse-T setup. The timer assigns no cost to the individual constituents. [B253 stage evidence](../batches/253-cold-first-transaction.md) | Screen replacing the full outer BGV parameter object with its compatible RLWE Q descriptor. Require exact output and lifecycle agreement before a balanced confirmation. |
| Does the four-key feature fold survive actual encrypted execution? | B254 uses the same Q0 pre-fold ciphertext and compatible realized keys. Both fresh draws pass through both states, with maximum paired complex energy difference about 2.45e-10. The selected key objects save 524,512 serialized B and 1,048,576 expanded coefficient B with two extra switches. The common correctness worker keeps the comparator. [Native differential](../batches/254-native-four-key-fold.md) | Keep the sampled accuracy-qualified smaller-bank option. Preserve six keys as the direct native baseline. Separately loaded peak memory and complete CPU costs remain open. |
| What does Lean establish? | Any subset of the available rotation gates sums to an offset from a vector of per-key counts. Lean bounds the finite support by the product of the count intervals and checks the concrete 64-feature quotient. [Frozen theorem](../batches/254-fold-support-lean-spec.md) | Use this bound within B252's path model. It gives no native error or performance claim. The attaining binary composition is published prior art. |

The most informative next classifier change is the input
parameter preparation. Bigger scenarios still require a
protected encrypted ingress, a costed next model consumer,
uniform precision and matched security. [Continuation](../continuation.md)
