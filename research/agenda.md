# Next bounded research batches

Batch 016 closes the original two-cycle comparison at a measured
3.73% paired latency reduction, below the frozen target. In the
shared-return comparison, mixed Trace passes the sampled full-ring
contract and saves 120 MiB of loaded coefficients. Neither mixed
timing window qualified. The full-prefix catalog sets an exact
minimum above the 10% payload target.
[Decisions](decisions/batch-016.md) · [Continuation](continuation.md)

## Highest-value discriminating experiment

Evaluate consumer-specific Q-prefix capping with a common cap
policy for the native and mixed baselines. Start from the maximum
Q level of every actual consumer and compute the compatible key
union before measuring. Retain key 15873 at full Q wherever Trace
uses it. Use a suffix-only key to test identical native results
from the full material and its capped counterpart on every active
consumer prefix. Check exact key shape, contents and orientation
and retain both ciphertext cycles. The first gate is a real
resident union reduction under matched caps. This is a separate
intervention with its own CPU window, precision and timing rules.
[Consumer evidence](constructions/mixed-trace.md) · [Level-aware prior art](literature/rns-joint-planning.md)

## Discovery tracks

| Track | Evidence and next gate |
| --- | --- |
| Generalized secret-key basis | Keep implementation gated. The two exact graphs favor or tie the rewritten lazy baseline. The verification oracle must show a win with actual retained basis requirements and key costs before expanding this track. [Batch 013](constructions/secret-basis-and-shared-error.md#automorphic-secret-features) |
| Shared-error precision | Both expensive operations survive the shared score contrast. Held-out client decisions improve over marginal bounds and tie the simplified baseline. Try a graph whose best direct contrast/CSE still requires a different feasible execution policy, with uniform primitive bounds. [Batch 014](constructions/shared-score.md) |
| FHE-aware public weight coordinates | The pinned Prune Stories260K fixture lowers a held-out error proxy and preserves actual same-input first-block outputs. Work and key inventory are equal, numerical changes mixed, and identity remains default. Larger policy changes must preserve RoPE, persistent cache semantics and actual held-out CKKS gates. [Prune FHE](https://github.com/RandomAccessMachines/prune-fhe/tree/main/research) |
| Native real refresh | Start with a real affine → activation → refresh → affine cut. Compare complex packing, standard refresh with CI conversion, native CI refresh, and only then compatible grouped switching. Match real payload and output error. One-branch obstructions do not apply to a scheme whose phase and message distributions are chosen on the real subring. [CI-CKKS](https://eprint.iacr.org/2026/2618) · [CI-GL](https://eprint.iacr.org/2026/2887) |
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
