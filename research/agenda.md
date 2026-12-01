# Next bounded research batches

Batches 010–013 reran grouped switching under balanced order, located the
full-refresh precision failure at generic Trace, proved a full-phase branch
capacity bound, and screened two changes to computation state.
[Decision record](decisions/batches-010-013.md) · [Resume commands](continuation.md)

## Highest-value discriminating experiment

For the recorded 128-slot p56+786433 fixture, replace only generic Trace
with the exact grouped rotate/add schedule under the fresh grouped return.
Keep the existing one-56 suffix and use the same inputs, public stage
contract, and controls. Record a phase residual after each Trace operation,
its complex leakage contribution, selected keys and their bytes, and the
projected output at level 2 and scale $2^{31}$. The one-56 control should
first use identical-mask return preaggregation so that known online work
does not bias a later timing comparison. Prepare the experiment at small
degree and then run a bounded independent-key paired screen at $N=32768$.
It distinguishes bad generic digit sizing from an inherent bridge limitation.
[Bridge evidence](constructions/asymmetric-refresh.md)

## Discovery tracks

| Track | Evidence and next gate |
| --- | --- |
| Generalized secret-key basis | The exact small-graph oracle with live support and key IDs ties or loses to lazy placement plus automorphism rewriting on both tested graphs. Carry candidates to encryption only when a nontrivial fan-out graph retains an improvement after common automorphism, hoisting, gadget storage, and output normalization are priced. [Batch 013](constructions/secret-basis-and-shared-error.md#automorphic-secret-features) · [HEIR](https://heir.dev/docs/design/relinearization_ilp/) |
| Shared-error precision | Track shared source identifiers through public linear maps and an actual nonlinear CKKS parent. The next gate is a bound from real encoding/rescale/switch parameters on a held-out pair-score graph. Compare marginal bounds and an explicitly projected margin at the same requested outputs. Record whether a cheaper mode would satisfy both the score and margin requirements. [Batch 013](constructions/secret-basis-and-shared-error.md#shared-nonlinear-parent-and-a-score-contrast) |
| FHE-aware public weight coordinates | Prune FHE owns the checkpoints and compiler layout. The Herdr-delegated toy GQA cut preserved output under compatible pair scaling, with equal rotations, keys and level. Identity stayed the default. Larger conditioned transforms must improve a held-out FHE outcome while respecting RoPE and cache coordinates. [Prune FHE research agenda](https://github.com/RandomAccessMachines/prune-fhe/blob/main/research/agenda.md) · [FPTQuant](https://proceedings.mlr.press/v306/van-breugel26a.html) |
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
