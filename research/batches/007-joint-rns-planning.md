# Batch 007 specification

Baseline `07ebd1a`. The independent review identifies the unequal CRT construction as prior art in Kim, Lee, Seo and Song, CRYPTO 2023, §4.1. This batch studies planning over that existing construction while holding the ciphertext chain fixed. [Primary paper](https://eprint.iacr.org/2023/413)

## Mathematical problem

The ordered ciphertext chain is `q[0:n]`. Each candidate auxiliary basis has product P, d limbs, and cap floor(P/4). An edge `(i,j)` is feasible when the product of `q[i:j]` fits the cap. A full partition is a path from 0 to n. At a switch using ℓ active Q primes, the edge contributes one digit exactly when i<ℓ, with active modulus `prod q[i:min(j,ℓ)]`. Centered source digits are at most half this product minus one half. Under a common bound E on every evaluation-key row error norm, the switch-error bound at that prefix is the row-magnitude sum times E/(2P), plus the unchanged destination-secret rounding term. This is a deterministic bound, not an observed CKKS slot error.

The public workload is a fixed sequence of switches with key labels, prefix lengths, and per-key maximum demanded prefix. A serialized key is modeled as one row per intersecting digit stored at its maximum demanded prefix, with two polynomials at that key's QP basis. Residency uses explicit first-through-last use intervals and eight-byte coefficient words. Actual heap or selective eviction is outside this model. For each time coordinate store the sum of resident key payloads. Include each active prefix's digit bound and row count, online key coefficient traffic, complement forward NTT counts, and full transform counts. One initial Q INTT and two P INTT plus two Q NTT for exact NTT-domain lowering contribute 3ℓ+2d transforms per call. Preserve each additive coordinate at the same partial endpoint. Apply peak residency and noise ceilings only to complete paths. Auxiliary bases are a finite public catalog of actual NTT-compatible primes. Compare complete objective vectors across bases by exact rational error weights and modulus products. The resulting optimum is relative to a fixed order, workload, key materialization model, and catalog.

## Frozen Lean targets

- `Mollu.RNSPlanning.prune_covers`. For finite cost-coordinate type I, pruning a list of cost functions I → ℕ yields a subset of the input, and every input vector is at least one retained vector in the pointwise order.
- `Mollu.RNSPlanning.prune_antichain`. The same executable pruning produces a list whose distinct positions are pairwise incomparable under the pointwise order. Exact ties keep one cost.
- `Mollu.RNSPlanning.step_covers`. If for each incoming edge the retained predecessor vectors cover its exact predecessor list, pruning the concatenation of their edge-shifted lists covers the corresponding complete edge-shifted list. In particular no Pareto-minimal cost is lost.
- `Mollu.RNSPlanning.minimal_cost_retained`. If a covering list is a subset of the exact candidates, every cost with no strictly dominating exact candidate occurs in the covering list.

Proof scope is the executable pruning and composition of finite nonnegative cost vectors. Python enumeration and the backend are differential evidence. The theorem does not guarantee small frontier length or optimize an unrestricted graph.

## Required discriminants

Exhaust all 65,536 contiguous partitions of the 17-prime profile as an independent oracle. Confirm the review's lower coefficient-error proxy at equal top-level rows and locate precisely where it loses prefix rows. Test whether the same partition remains feasible at two 37-bit primes and at smaller real bases. Compare the optimal plans of at least two public use traces. Show at least one reason top-level scalar pruning can lose a feasible or superior lower-prefix plan.

In the Go experiment the exact CRT representation must match the prior reference, including midpoint coefficients and restriction of the full bank to lower prefixes. Apply duplicate-transform elimination and exact lifting changes equally to singleton and grouped comparators. Use N=32768 with the same Q, P, source and destination distributions and declared output precision where feasible. A related-key/bootstrapping security claim requires a separate game. Keep any changed auxiliary basis, phase noise, coefficient payload, peak resident process memory and latency distinct.
