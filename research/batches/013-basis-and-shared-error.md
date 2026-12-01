# Batch 013. Frozen secret-feature and shared-error pilot

Frozen 2026-12-02 KST. Batch 011's one-P suffix stays the experimental
refresh baseline. Here the workload selection asks whether to retain a richer
secret feature basis and whether to retain error provenance. The two questions
use separate evidence. Prune FHE owns the public-weight coordinate transforms.

## Secret-feature scheduling

For an automorphism `σ` of finite order `k`, feature `α∈ℕ^k` evaluates
to the product of `σ^i(s)^α_i`. Coefficients use ordinary ring addition and
convolution on the feature indices. `σ` acts on both coefficient and feature
label. A conversion of a noncanonical label `α` uses material whose phase
under `s` is the corresponding monomial and an explicit residual. Count one
feature conversion for each removed label at each site. Record the full key
identity set, peak terms including the temporary product, and coefficient
ring operations. The pilot uses distinct symbolic labels for costs even where
they coincide on a particular numerical secret.

Enumerate all allowed partial conversions at each SSA node on a fixed small
graph. Retained cap is five terms including the constant. Compare eager
normalization, degree-only lazy relinearization with canonical-input rotation,
and the generalized feature basis. Carry the actual key inventory in each
history. Include an automorphism-commutation rewrite in the canonical baseline
when a single automorphism applies to both product inputs. Check exact phases
modulo 17 in a negacyclic degree-four ring. This is an exact symbolic and cost
oracle. An implemented encrypted kernel, gadget row prices and security of
these richer published messages remain prerequisites for a deployment result.

## Shared-error pilot

Treat the bounded noise identifiers as common deterministic variables. Two
real output errors are `sum B_i ξ_i + r`, each remainder bounded
individually. Shared term identities must reflect the actual graph, including
scale alignment and local rounding. Model marginal intervals and an explicitly
formed contrast as independent baselines. The target below certifies a
generic pairwise contrast, including the error between two score margins.

```lean
theorem margin_abs_le {I : Type*} [Fintype I]
    (left right source : I → ℝ) (r₁ r₂ e₁ e₂ : ℝ)
    (unit : ∀ i, |source i| ≤ 1) (left_bound : |r₁| ≤ e₁)
    (right_bound : |r₂| ≤ e₂) :
    |((∑ i, left i * source i) + r₁) - ((∑ i, right i * source i) + r₂)| ≤
      (∑ i, |left i - right i|) + e₁ + e₂
```

Use an exact fixture with a shared square and two different linear residuals.
An encrypted correctness pilot uses a single degree-256 CKKS fixture and both
outputs at the same scale and level. Explicitly verify shared parent and exact
scale alignment and record real and complex slot errors. The CKKS samples
check a correlation prediction. The general deterministic theorem is
conditional on bounds on actual local errors. No refresh mode, modulus
reduction or LLM quality claim enters this pilot.

Stop after the exact graph and one encrypted fixture. Promote generalized
bases only where they improve the observable modeled frontier relative to
the strongest tested rewrite at the same output basis. Promote shared
errors to modulus selection only after deriving actual per-source bounds
and passing a held-out graph with relevant margin targets.

## Exact fixture revision

The initial degree-four fixture above gives exponent five order two. The
oracle uses degree eight so the cyclic action by exponent five has order
four modulo 16. This revises the executable example's ring and keeps the
feature definitions, public cap, selected operations, and frozen Lean
statement. The independent reviewer checked the changed order and repeated
the schedule comparison. [Batch 013 review](../reviews/batch-013.md)
