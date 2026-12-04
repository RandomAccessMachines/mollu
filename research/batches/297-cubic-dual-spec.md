# Batch 297 · Fixed-branch cubic feasibility

The exploratory model was frozen locally after B296. Use
the original paid chart at F24. Let w be the stored T2
word and t the encoded T1 word. Allow any real
coefficients in y = A(w)+t B(w), where A has degree at
most 14 and B degree at most three. The normalization
of t and w rescales coefficients and does not change
these degree restrictions. The result y must stay in the
original ideal Chebyshev T8 branch and its image must
stay in the F40 chart. Apply the exact B272 F40 coefficients
in ideal arithmetic and the original 5e-4 gate.

Use all 33 carry sectors and 40 energy values per sector.
The roster is the union of the 33 uniform values with
step 1/16 in [-1,1] and the first eight B296 energies.
The exploratory Chebyshev-coordinate LP used branchwise
floating-point inverses to propose twenty constraints
supporting an infeasibility witness. The minimum numerical
cosine slack was approximately 4.935e-6. The solver is
not evidence of infeasibility.

Freeze the proposed support and outward dyadic cosine
bounds. Check each boundary exactly in its prescribed
branch, the F40 chart and beyond the required output
interval using exact rational evaluation and a square-root
enclosure for the clear target. Reconstruct a nonnegative
dual with exact rational arithmetic. It must annihilate all
19 coefficient columns and give a strictly negative weighted
right-hand side. The support may prove failure for the whole
roster even when most original constraints are unused.

The decision concerns the loose ideal polynomial model
with these fixed degrees and branches. It gives no result
for higher degrees, other features, other branches, a
bypass at a different stage, encrypted correctness,
security, cost or timing.
