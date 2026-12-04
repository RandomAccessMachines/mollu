# Batch 285 · Trace the stock scalar on the smaller CtS basis

Frozen 2026-12-04 KST from Mollu `6323a82`, after the exact
B284 screen and before any backend observations. Compare the
B282 control at F = 2²⁰ and inverse output scale 2²⁰ to the
least-QP qualifying B284 row at F = 2²⁴ and inverse output
scale 2³³. Test that single new row. Both have N16384,
the B281 q0, q1 and P0, and the same chart, degree-28
cosine, three double angles and degree-15 inverse. The
middle primes and the CtS-only top prime are the B284
intervention. Keep the exact twenty B282 coordinates and
the 5e-4 final absolute complex error contract.

Generate the stock one-factor, sixteen-diagonal public CtS
matrix for each basis. Decode the actual encoded diagonal
from Q0 after undoing Montgomery representation and the
BSGS shift. The public principal-phase readout requires a
centered bound on the unrounded physical coordinates.
Report peak absolute error in scaled coefficient units
of the diagonal's slot embedding and compare the signed
integer Q0 polynomial coefficients in matching stored
ordering. A nonempty candidate qualifies this public gate
if every stored Q0 coefficient differs from the control by
at most one. This gates the public operand test alone.

For each qualifying profile evaluate the scalar on an
encoded, zero-mask degree-one ciphertext with a real stock
relinearization key at Q13/P0. Decode the input, post-offset
vector, stock Chebyshev powers T2, T4, T8 and T16, the cosine
at Q8, each double angle at Q7, Q6 and Q5, and the inverse
at Q1. Compare every scalar checkpoint with clear evaluation
from its actual predecessor and from the nominal coordinates.
Require the manually observed path to reproduce the stock
EvalMod output, including ciphertext words and metadata.
Verify zero masks, finite complex errors, representation
metadata and the expected terminal scales. Use the terminal
gate for the profile's decision. Intermediate differences
localize sampled error and are interpreted in their own
physical units.

If the selected candidate passes the final zero-mask gate,
sample one fresh encryption with the same issued key and
repeat the scalar trace and final gate. Stop at the first
failed gate for the candidate. Record failed gates and API
errors distinctly. Count the actual key objects. This is a
correctness and diagnosis experiment, without timing,
encrypted CtS, protected chart lineage or a native join.
