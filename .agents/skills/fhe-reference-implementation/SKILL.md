---
name: fhe-reference-implementation
description: Build exact or CPU-executable reference artifacts for a specified FHE algorithm.
---

# Fhe reference implementation

- Use the accepted Lean definitions as the interface. Preserve multiplication order, slot-index direction, domain, and modulus representation.
- Use Lean execution for exact small fixtures and the pinned Lattigo evaluator for CKKS components when applicable. Compare independently computed reference outputs on the same semantics.
- Report units and boundaries for rounding, levels, scale, supported inputs and allocation. Describe the verified correspondence at the strength the evidence supports.
