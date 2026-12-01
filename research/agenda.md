# Next bounded research batches

Batches 007–009 address the independent review through a matched standalone switch, verified Pareto pruning, arbitrary grouping and related-key operation correctness. The next priority is the active auxiliary basis for the whole encrypted workload. [Decision log](decisions/batches-007-009.md) · [Continuation state](continuation.md)

| Priority | Falsifiable hypothesis | Advance condition |
| --- | --- | --- |
| 1 | An auxiliary basis with a larger first prime can preserve the precision of the dense-to-sparse bridge under a comparable total QP. | Model each edge's actual active P and its published rows. Measure the bridge and resulting ModRaise accuracy at matched output precision. Compare to the measured native refresh at the same output contract. |
| 2 | Joint exact plans can improve actual residency or online traffic after packing, batching and dealing with key lifetimes. | Validate on real operation traces with selected-key allocation. Compare against the stronger arbitrary, Seo–Min, level-aware and public kernel baselines. Include seed expansion and hoisting work when used. |
| 3 | A supported encrypted refresh can benefit from the grouped kernels. | Require matched post-bridge error, restored depth and key exposure before running the full paired refresh. Use current estimator assumptions and record whether full KDM remains open. |
| 4 | Restricted branch-safe or projected workloads can avoid publishing source evaluation material or reduce stored state. | Specify permitted algebra and slots, small-root or retained-channel conditions, how the output is used, and the actual key distributions. Preserve strong generic obstructions. |
| 5 | The previously observed public precision choices, matrix arithmetic and key schedules extend to a usable graph. | Certify numeric modes, reach an executable matched native matrix comparator and price representation conversion and cache lifetimes. |

## Encrypted inference workload map

Consider the measured four-query prefill and one-query decode fixtures with eight features and persistent context. Keep symbolic production dimensions separate, for example $L=4096$ context positions, $d=4096$ channels and $V$ vocabulary entries. The current encrypted fixtures include both attention contractions, projections after refresh, and repeated cache appends.

| Workload | Prefill | Single-token decode |
| --- | --- | --- |
| Q/K/V and vocabulary projection | Apply public weights to a token batch. Explore aligned block structure and shared decompositions. | A vector or a few shards dominate. Test overlaying one projection with an already amortized refresh. Unstructured dense weights can expand cyclic support. |
| Attention and tensor contraction | Compare a batched $QK^T$ and product by $V$ with matrix-native trace and slot-native plans. | Compare $1\times d$ query against encrypted cache of length $L$ and price conversions every step. Include an encrypted row update and output selection. |
| Softmax, RMSNorm and polynomial activations | Test common public domain and optional functional refresh over blocks. | Certify error intervals for each generated token and retain incoming error between refreshes. |
| Approximate argmax and token selection | Cost the arithmetic-to-comparison conversion if logits are encrypted. | Compare fixed-length and padded decoding with public metadata. A secret stopping condition, cache access or dynamic precision decision can reveal information through the trace. |
| KV cache and state transitions | Pack initial cached state by head and position with explicit public layout. | Test rotation-key reuse, physical ciphertext retention and memory bandwidth for repeated updates. Distinguish logical traffic from measured allocation and peak memory. |

Repeated inference requires both compact outputs and a secure release model. Compiler paths that change batching or sequence length need matched semantics before comparison. [Structural bottlenecks](baselines.md), [Assumptions](assumptions.json)
