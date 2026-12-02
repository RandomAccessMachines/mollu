# Batch 058 isolate the first failing BGV square

Frozen 2026-12-03 KST after the Batch 057 decode and before
these ablations. Reuse both evaluated BGV profiles, their exact
moduli and the first 32 held-out queries. Draw one fresh key per
profile and plaintext prime. Batch 057 fails first at the gated
branch's first square in all 12 profile, lane and key combinations.
This experiment localizes the failure. It does not optimize Q and P.
[Batch 057 protocol](057-wide-bgv-ffn.md)

For the same actual projected ciphertext compare degree-two
tensoring, relinearization of that exact tensor, and the scheduled
rescale if applicable. Inspect each result before the next step.
Freeze the source gate ciphertext. Build the exact field reference
independently and compare complete packed vectors through the
declared batching and scale conventions.
Also execute a second square for each source when the first
scheduled square is exact. The nonexact first square remains in
the raw artifact. Record the active Q basis, stage, degree, mod-T
scale, mismatching slot count and exact centered phase-difference
norm. A modular phase difference after an error is a diagnostic.

The second source is a fresh symmetric encryption of exactly the
same gate vector at the same initial level and mod-T scale. It is
an oracle reset for prior affine error. It carries client knowledge
of every gate coordinate and provides no new noninteractive
deployment path. If this arm fails, inexpensive refinements of
the current projection alone cannot establish feasibility on the
tested arithmetic path. If a raw degree-two tensor already has
the large residue error, changing relinearization, output
serialization or the last rescale alone cannot explain that first
observed failure. If the failure appears strictly later, isolate
that next operation in the receipt. Advance only a candidate that
passes the exact gate using the actual noninteractive input.

Reuse the same batched operations, public matrix, caps, secret
and error laws. No timings, widened modulus or retuning of the
integer polynomial. Stop at the prescribed samples. The next
representation must address the first demonstrated mismatch.
