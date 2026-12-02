# Next bounded research batches

Batch 036 folds a 19-point signed activation into one 16-entry
negacyclic table and reduces the wider TFHE key bank by 18.24%.
Packed CKKS keeps a smaller bank and uses less wire I/O per
vector at widths 8 and 16. The exact graph needs degree 17 if
its activation is one shared polynomial under the 0.25 gate.
[Activation study](decisions/batch-036.md)

## Highest-value discriminating experiment

Test one packed signed activation followed by a dependent affine
map with defensively sampled, initialized keys. The stock
BatchBoot artifact's full-torus smoke requires both a centered
test table and a valid zero-exponent rotation. The corrected
three-bit identity passes. Use the exact five-bit signed table,
then charge actual key storage, packing, and conversions before
choosing a wider experiment. [BatchBoot audit](decisions/batches-037-038.md) ·
[Continuation](continuation.md)

## Discovery tracks

| Track | Evidence and next gate |
| --- | --- |
| Generalized secret-key basis | Keep implementation gated. The two exact graphs favor or tie the rewritten lazy baseline. The verification oracle must show a win with actual retained basis requirements and key costs before expanding this track. [Batch 013](constructions/secret-basis-and-shared-error.md#automorphic-secret-features) |
| Shared-error precision | Both expensive operations survive the shared score contrast. Held-out client decisions improve over marginal bounds and tie the simplified baseline. Try a graph whose best direct contrast/CSE still requires a different feasible execution policy, with uniform primitive bounds. [Batch 014](constructions/shared-score.md) |
| FHE-aware public weight coordinates | The pinned Prune Stories260K fixture lowers a held-out error proxy and preserves actual same-input first-block outputs. Work and key inventory are equal, numerical changes mixed, and identity remains default. Larger policy changes must preserve RoPE, persistent cache semantics and actual held-out CKKS gates. [Prune FHE](https://github.com/RandomAccessMachines/prune-fhe/tree/main/research) |
| Native real refresh | Batch 019 provides stock CI-to-Standard-to-CI refresh and a packed Standard arm on the real affine cut. Native CI refresh remains open. Compare it before adding grouped switching. Match real payload and output error. One-branch obstructions do not apply to a scheme whose phase and message distributions are chosen on the real subring. [CI-CKKS](https://eprint.iacr.org/2026/2618) · [CI-GL](https://eprint.iacr.org/2026/2887) |
| Ring degree × module rank | Retain all $f_j$ in $f(X)=\sum_jX^j f_j(X^r)$. The $r$-component product includes a wrap by $X^r$ and cross terms, so this is an extension module action. Check inverse and automorphism at small degree, then price entry/exit and keys against direct small-ring and full-ring prefill/decode. Security remains separate from equal $nr$. [HERMES](https://eprint.iacr.org/2023/1244) |
| Numerator/denominator | For $d>0$ the RMSNorm of $n/d$ has denominator $\sqrt{\|n\|^2/h+\epsilon d^2}$. Count the eliminated reciprocal and all products, magnitudes and ciphertext lifetimes. The first gate is a single-head approximation with a public positive lower bound on $d$. Multiple unrelated head denominators and long residual paths can defeat the trade. |
| Mixed-radix geometry | Start from the published 2-and-3 cyclotomic design. An exact small rectangular contraction should count padding, native row/column automorphisms, transforms and transitions into the chosen refresh. Apply a different security screen before comparing ring dimensions. [Mixed-radix bootstrapping](https://opencryptology.org/2026/853) |

The research tracks above do not duplicate functional refresh, CKKS
scheme switching, general lazy relinearization, layer budgets, KV reuse,
BSGS, or slot-versus-matrix baselines. Task-level token decisions also need
a leakage model and a protocol for the output release.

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
