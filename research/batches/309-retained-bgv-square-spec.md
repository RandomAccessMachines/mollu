# Batch 309 · Retain a second BGV limb for the live square

Freeze on 2026-12-04 after the native [B307 refusal](307-masked-score-square.md).
Keep one client, all 4,096 B301 inputs, the same two learned layers
and ten original integer scores, and the exact field square of their
first-two raw-score contrast. The proposed change is one retained RNS
limb. Use the standard BGV ring, `T=147457`, no P moduli or evaluation
keys, and ordered Q primes
`(1125899906826241,194723964682241,33538049,33292289)`.

The inserted prime is 48 bits and congruent to one modulo 16384. It
is the smallest such prime whose retained product with the existing
Q0 gives a centered radius of at least eight times the largest exact
integer-square coefficient from B307. This rule uses public published
failure evidence and does not change on new draws. It buys a margin
over the previous four actual phases. The new ciphertext distribution
and its phase bound require separate checks.

## Output paths

Run each original layer once and remove the same two old divisors in
the same order. The input now uses level three, the hidden ciphertexts
level two, and the ten live scores level one. Preserve original score
delivery by copying and projecting those ten ciphertexts to the Q0
limb, with no additional rounded division or tag change. This projection
commutes algebraically with selecting that kept coordinate of the
ordinary drops. Numeric correctness still requires centered headroom
at Q0 and exact scores on the executed profile.

Form the raw-score contrast on the two live degree-four heads at level
one. Restore their joint-center difference at the existing field tag.
Square it with the keyless ordinary tensor over the retained product,
keeping degree eight at level one. Serialize it in a separate tight
frame, next to the original ten-score tight frame. Check all field
square slots and all trusted canonical integer-square recoveries under
the same B307 margin contract. The live retained ciphertext is usable
with field semantics. It does not carry wide integer semantics for an
arbitrary subsequent workload.

## Gate and price

Use exactly four independent fresh draws on the fixed corpus without
rescue, retries or per-draw parameter selection. Check all hidden and
original score outputs, input and both output frame sizes, received
shapes and tags, and the exact contrast, field square and integer
square. Retain the active centered phases needed to replay coefficient
wrap. No ciphertext components, decryption keys or randomness are
archived. Check the actual normalized square identity and quotient
modulo T. An arithmetic miss rejects this row.

The estimated physical request, original reply and square frame are
9,699,360, 1,280,032 and 451,616 bytes. Compare these with actual frame
lengths. Count the square's extra frame and one extra active limb in
the earlier encrypted layers. This is a correctness and packet-size
qualification. Timing, matched security, peak memory, no-setup work,
and uniform masked correctness remain separate questions. A later
comparison needs a CI profile qualified on the same full live square
contract. Simply squaring B306's released CI ciphertext violates its
centered-capacity model.
