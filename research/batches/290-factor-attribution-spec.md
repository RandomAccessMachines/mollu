# Transparent attribution for the degree-14 real factors

Freeze against B289 native `fd0b331`. Reuse only public zero-mask
B286 subring input coefficients and directed canonical evaluations.
Reconstruct each B289 factor with its actual scale under stock
T8/T4 Chebyshev splits from Q13 to Q9. Keep the B289 branch
polynomials and ring geometry fixed. Compare exact coefficient rounding
and four separately propagated rescale residuals. Require at most 1e-8
complex difference at both archived factor checkpoints for attribution.
Reject the conjectured schedule or scale operands if it misses. Run
neither a new fit nor a native or timed campaign in this preflight.
