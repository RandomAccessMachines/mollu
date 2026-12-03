# Batch 126 · Distinguish multiplication from transport

Frozen on 2026-12-03 KST after Batch 124's two-draw result.
The separate and bundled transports decoded every native
coefficient. Native invariant multiplication failed every
envelope of four ciphertexts under both small field pairs.
Fresh native controls passed on that same Q/P basis. Keep the
coefficient domain and use the same transported ciphertexts
to compare different right-operand actions.

Use the two Batch 124 field pairs, the twelve frozen probes,
two fresh draws, the same original three-digit rotation bank
and a separate `G=17` warmup. Compare the best separate
two-lane payload with the combined two-lane payload. For each
realized transported ciphertext, compare these operators.

- Raw public coefficient scaling by the centered residue of
  `G`. This is an error diagnostic and requires public G.
- Ordinary BGV ciphertext multiplication at the same Q/P,
  with the new encrypted G at scale one. This keeps ring
  phases modulo Q through tensor and relinearization.
- Prepared native RGSW multiplication by the centered field
  residue of G, with raw gadget plaintext and the same
  target secret. Charge its issuance and serialization.
- For a shared bundle, a single native RGSW multiply by
  `G` before demultiplexing, shared by both readers. Compare
  the residues with the common integer obtained by rounding
  `B·phase/Q` and record the exact centered integer error.

Every method targets `a·G mod p` at the same scale. The
three per-field operator diagnostics consume identical
coefficient ciphertexts. First modes rotate by probe and
draw. Within each source packet rotate the first per-field
operator. Trusted checks cover all 8,192 coefficients plus
selected phase equations. For ordinary BGV, independently
compute the two selected coefficients of the negacyclic
product of the two `p·phase` polynomials modulo Q. The
difference from the actual relinearized product is its
residue at that boundary. Also compare public scaling with
the same-modulus RGSW action. For the shared product keep
the input and output phase of the common polynomial so the
two field reads can be replayed as congruences. A coherent
integer error is recorded separately from exact gate passes.

The prepared RGSW arm changes the input contract and the
published evaluation material. A passing result would
qualify this coefficient product with a prepared left-hand
lookup and a prepared right-hand gadget. It would not
establish the cost of native gap construction from an already
encrypted model state. Local timers include lookup, degree
raise, projection and the actual operator, with per-request
gadget preparation separate. Failure remains useful when it
identifies the first nonviable operator.
[Scale-invariant switch antecedent](https://eprint.iacr.org/2018/758) · [B124 phase contract](124-bundled-coefficient-fields.md)

## Outcome

| Field pair and transport | Public scalar passes | Ordinary encrypted BGV passes | Field-specific RGSW passes |
| --- | ---: | ---: | ---: |
| (113,257), separate | 24/24 | 0/24 | 24/24 |
| (113,257), bundled | 24/24 | 0/24 | 24/24 |
| (257,641), separate | 24/24 | 0/24 | 24/24 |
| (257,641), bundled | 0/24 | 0/24 | 0/24 |

Public scaling and RGSW have identical recorded mismatch counts
in every arm. For the narrow pair both field-specific operators
match the full 8,192 coefficients of all four outputs. The
median diagnostic ready CPU is 59.763 ms bundled versus
116.606 ms separate. Its paired ratio is 0.51228. The reusable
RGSW-only dependency set is 124,125,320 serialized bytes, and
two field-specific prepared gadgets cost 1,048,960 bytes per
gap. The worker also loads the native relinearization key for
its ordinary control. Input issuance is outside these timings.

The verified ordinary tensor boundary has maximum selected
relinearization residual 3,855 raw Q words. Removing this
residual changes none of the 768 checked selected outcomes.
The native gap noise remains in the ordinary tensor. In the
older invariant experiments ciphertext-lift and quantization
contributions were not separately observed.

The single raw G gadget before demultiplexing passes four
narrow envelopes and zero wide envelopes. Both receivers
decode residues of the same integer `round(B·phase/Q)` at
every selected point. Its centered error spans `[−15,15]`
for the narrow and `[−86,59]` for the wider pair. Applying an
ideal scalar to the measured common input gives the same
rounded integers at all 192 distinct selected positions.
The observed common failure already occurs with ideal scalar
action. Keep distinct centered scalars for these two fields.
[Raw](../../benchmarks/batch-126-field-operators-raw.json) · [Replay](../../benchmarks/batch-126-field-operators-replay.json)
