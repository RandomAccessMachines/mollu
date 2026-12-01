# Batch 014 · Trace-plan follow-up sample

Freeze after the five-arm confirmation. Keep N=32768, 128 complex slots,
Q and P=P0×786433, one actual grouped return, the one-P remaining suffix
and the exact prior projection contract. Generate one fresh key/input
draw. Compare the minimum public-bound layouts among 14 and 15 rows,
both uniform, with the public fixed-work schedule (16,16,16,15,14,14,14).
Use the minimizing public-bound layout at each selected row count.
All three arms share the same frozen pre-Trace ciphertext and Q-scale
state. Apply the same exact implementation and Galois elements, with
each step consuming its own arm's previous output. Prepared banks share
identical rows for the same Galois element and layout intersection.

Report the modeled limb work, final centered coefficient residual both
with and without upstream error, and maximum complex projection error.
This is one supplemental correctness draw. For the application gate,
the staged schedule advances only if the cheapest qualifying uniform
schedule costs more than the staged schedule. An equal-work coefficient
tradeoff in a hypothetical bound model remains a separate result.
