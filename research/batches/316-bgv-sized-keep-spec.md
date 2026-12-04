# B316 · Qualify one wider retained limb at standard N8192

Frozen on 2026-12-04 before native execution. Keep the B315
standard ring, explicit native root order, plaintext modulus,
samplers, two row copies of 4,096 queries, and both original
division primes. Replace only its retained prime with
`4773235761119233`. The B315 replay selects this first prime
on the 16384 grid with centered radius covering eight times the
largest B315 archived unreduced square coefficient. Treat this
as a sample-based sizing policy. The experiment can falsify it
on fresh native phases.

Use four fresh masked independent keys. One uses B303's public
synthetic panel, two use the fixed B301 mixed panel and one uses
the disjoint B305-style panel `mollu/b316/fresh/v1`. Keep the
same original and square release checks as B315 on both rows.
Run every frozen draw even if precision fails. Record actual
frames, exact centered phases, field and integer outputs, and
independently check wraps. The predicted complete packet uses
23,563,360 B. This is a correctness and cost-shape experiment.
Timing and a joint concrete security ranking are outside the gate.
