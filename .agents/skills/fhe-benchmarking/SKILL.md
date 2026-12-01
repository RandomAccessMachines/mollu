---
name: fhe-benchmarking
description: Run fair CPU experiments and audit complexity, precision, or memory comparisons between FHE candidates.
---

# Fhe benchmarking

- Choose an optimized relevant baseline and pair input, modulus, packing, output scale and level, error tolerance, and exposed keys. Record all deliberate differences.
- Separate preprocessing, refresh and application suffix timing when the construction removes one of those boundaries. Preserve raw samples and exact commands.
- Measure CPU time and allocation. Count operation and key unions explicitly. Keep stored material, allocator churn and peak live memory as distinct quantities.
