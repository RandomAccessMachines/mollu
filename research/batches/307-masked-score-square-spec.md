# Batch 307 · Masked score-contrast square

Frozen on 2026-12-04 against [B306](306-recentered-dense-client.md)
at `8405458fa07b8b6c4fd7b18ad5ac3244e03ca2d3` and the exact
[score-contrast scout](307-score-contrast-scout.md) at
`1716e12fe240ffb232e4d50d89f148eef40593f2`. The question is whether
ordinary BGV can square a live degree-four output at its existing
active prime while preserving the score and field contracts.

## Fixed input and executor

Use four independent freshly sampled client secrets and masks,
one client per complete 4,096-slot B301 confirmation, pilot and
synthetic corpus. Use B306's native BGV plan, fixed trained integer
scores, 64 input columns, ten original output columns and both
existing drops. Keep the standard negacyclic ring at degree 4,096,
Q primes `(1125899906826241, 33538049, 33292289)`, `T=147457`,
the original sampling defaults, and an empty evaluation-key bank.
Record the sample count, input fingerprint, source revision,
binary identity, active moduli, levels, degrees and scale tags.
Run all four draws even if the proposed square misses its gate.

At the degree-four level-zero output, form the native same-draw
contrast of columns 0 and 1, with the public joint-center difference
`−17648` restored at the current scale `σ`. In the `T·phase` chart
the body increment is `center_T(σ·(−17648))`. Check the unchanged
ten original released scores and the exact live contrast over all
slots before interpreting any successor error. Square that native
ciphertext using the ordinary keyless tensor at the same active
prime, checking degree eight and the resulting tag `σ² mod T`.
The evaluator receives its public plan and ciphertexts. The test
decodes and measures the phases only at the trusted boundary.

The two tested contracts are an exact encrypted square in `F_T`
for a consumer with field semantics and an exact ordinary integer
square at trusted final decode. The integer decoder takes the
canonical nonnegative square root in `[0,(T−1)/2]` and squares
that integer. Reject values outside the root table. If the client
already receives the ten scores and only needs the square itself,
computing it from those scores locally is the terminal control.

## Exact admission and failure criterion

Write `u = center_Q(T·phase(contrast))` and `v` for the corresponding
post-tensor phase. Independently square `u` over the integers in
`Z[X]/(X^4096+1)` and verify `v = center_Q(u²)` coefficientwise.
The physical wrap vector is `(u²−v)/Q`. Since `Q` is a unit modulo
`T`, the full BGV slot decoder agrees on the squared field vector
exactly when every wrap quotient is zero modulo `T`, conditional on
the exact incoming contrast. Report centered modulus wraps, nonzero
quotients modulo `T`, failed field slots and failed integer slots.
Retain a first nonzero quotient and first failed slot per failing
draw. The archived phase words are trusted diagnostics on the
fixed public corpus under independently discarded keys. Preserve
the normalized phase words and integrity commitments. Publish no
decryption material, actual mask components or keys.

Freeze the formal finite-field claim as follows. For prime natural
`p` and natural magnitudes `a,b` with `2a < p` and `2b < p`,
equality of their squared images in `ZMod p` implies `a = b`.
For this batch the exact finite corpus supplies the public contrast
range. The theorem grants the field square. The B307 native and
integer replays check that separate precondition. Reuse
`Mollu.BGVDecode.centered_decode_exact_iff` for the per-coefficient
wrap criterion. A distinct hit in the canonical table is needed
before releasing an integer square.

The ordinary square is admitted on the sampled graph only if all
four draws meet all predecessor, tensor and output gates. A failure
with exact predecessors and matching wrapped phase closes this
unchanged profile. Keep the variables and caps fixed throughout
this batch. Timing, parameter matching, uniform masked correctness,
and later encrypted arithmetic with ordinary wide-integer semantics
remain separate questions.

The phase growth and modulus-switch mechanisms come from the
BGV construction. The experiment changes the application boundary.
[BGV modulus switching and relinearization](https://eprint.iacr.org/2011/277.pdf#page=4)
