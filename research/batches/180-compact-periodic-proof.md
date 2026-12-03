# Batch 180 · Frozen scalar depth statement

Frozen 2026-12-03 KST after the exact preflight fixed the
33-lift coordinate contract and before the Lean proof. Let
`c` be a real scalar circuit with public constants, addition,
public scaling and binary multiplication, as in
`Mollu.RawSelectorDepth.Circuit`. Give it 66 strictly ordered
real inputs, and a fixed midpoint `m`. Assume its values minus
`m` have strictly negative product at each consecutive pair.
Prove `7 ≤ c.depth`. The proof should extract 65 distinct roots
of the shifted polynomial in the disjoint open input intervals
and reuse the existing `2^depth` degree bound.

The [exact preflight](180-compact-periodic-spec.md) supplies the
two gain bands, the order of the 66 input lifts, and the reason
the contract would force these signs. The Lean statement assumes
the ordered samples and alternating signs. It does not prove
that a given lift appears in a native ciphertext, establish
precision from the ciphertext modulus, or bound a lookup or
a different operand representation.
