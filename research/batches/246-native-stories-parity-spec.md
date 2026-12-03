# Batch 246 · Native parity reply for the prepared Stories residual

Frozen on 2026-12-04 KST after the B245 finite discriminator and
before native sampling. Use the native B221 trained attention
projection and encrypted F13 skip stages for all 32 pinned Stories260K
pairs, 64 features, two panels and fields 1249, 1409 and 1601. Keep
the same degree 8192, ordered Q and P, same-secret prepared operands,
existing relinearization, and encrypted skip as in B221. Use two fresh
draws from its H32 secret and error laws. Compare both formats on the same
realized high-after-skip and fine ciphertexts. Preserve the base
projection check inside the harness. The compared release contract
is the exact signed residual high and original fine numerators, with
the `5e-4` residual gate. The pre-skip projection is a diagnostic.

For each of six field/panel paths, put `V=X^-1 F`. Return the actual
serialized degree-one `H+V−σ(H−V)` at modular BGV scale two, using
`σ(X)=−X`. Use the same q-level secret and one additional singleton
q/P Galois row for `g=8193`, shared across the fields and panels.
One public multiplication by `X^-1` shifts fine positions from
`512·l+8·f+7` to `512·l+8·f+6`. All selected high positions stay
odd. For the ordinary frames, serialize the two source ciphertexts.
For the packed frame, serialize and open the native ciphertext,
decode the unsigned whole-degree representation, split the selected
parities, evaluate the existing query roots and reconstruct both
integer coordinates by centered CRT.

Require each realized ciphertext phase to match the modular routing
equation on all ambient coefficients. Compare the original and
packed selected field residues and independently ordered query
numerators. Bound the absolute signed Galois phase increment by 18
under the B245 singleton estimate, and the final scale-two centered
argument by 6,395,492,348 on the prepared-input contract. Require zero
wraps at that packed boundary and all 2,048 per-draw residual features
within the inherited exact and model-error gates. Reject on any
failure, including a different degree, field, or modular scale.

Charge the actual added Galois wire, all six Galois calls, one
monomial and three ciphertext sums or differences per field/panel.
Record the actual serialized prepared input, common relin, added
Galois row, and both reply totals. Reuse the same pinned B219
arithmetic by a hash-checked Go overlay that observes only the
two native post-operation outputs. Measure correctness and bytes
on the two fixed draws. Timing and any claim against a full protected
Transformer deployment require a separate eligible campaign. The
B245 prior-gain-error witness limits this gate to prepared inputs.
[Exact phase and cost gate](245-stories-parity-reply-spec.md) ·
[Native B221 base](221-split-residual.md)
