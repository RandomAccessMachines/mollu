# Batch 187 · Exact carry correction on the B178 residue grid

Frozen 2026-12-03 KST before execution, after the separate B184
chart and B186 prime character results. This is the first exact
arithmetic gate for the missing protected address initializer.
Keep the actual B178 phase modulus `q'=2013265921` and input
weight limit 229. The B184 target period in address units is
`M=131072`. Thus `q'=Md+1` with `d=15360`. The declared
address is the nearest integer to `MR/q'`, modulo M, for
unwrapped `R=b+Σ_i a_i s_i`, where each public input residue
is centered and `s_i` is block-binary. The phase envelope is
the B178 gate around `F40/2^46`, in turns, with radius
`2^-19`. Preserve the existing B184 signed field and chart.

1. For the canonical centered representative of R, test the
   exact equivalence to rounding its quotient by d with ties
   toward zero. For unwrapped R write `R=dC+V` with
   `0≤V<d`. Resolve the address by
   `C + [2(MV−C)>q']`. Check the actual centered input
   weight bound and exhaust all possible remainders. The
   comparator is monotone in C; test the extrema and its
   transition. Preserve a non-midpoint counterexample to
   skipping the correction on an unwrapped representative.
2. Before applying the protected comparator, split each
   public mask coordinate and the body into its signed
   quotient plus nonnegative remainder. Verify the two
   resulting linear sums and exact redistribution against
   the literal phase on independent synthetic valid binary
   block samples. Record the remaining nonlinear operations.
3. Compute the newly admitted radius intervals on the actual
   B178 integer grid for all 264 tracked F40 words, including
   warmup. Compare the reachable address set with B184's
   optimistic final-round chart. Evaluate the existing
   finite chart on the complete new interval for each case,
   then check the real output gate under independently
   varying gains in their per-sample address sets. If this
   fails, retain the first repro. Keep the original chart
   fixed throughout this comparison.

This bounded gate computes exact clear arithmetic. It prices
neither a secure encrypted division circuit nor a protected
comparison, and it grants the recovered addresses at the
field read. A native admission needs the entire paid
initializer and B168 value boundary.
