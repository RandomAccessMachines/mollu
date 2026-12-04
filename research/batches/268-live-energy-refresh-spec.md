# Batch 268 · Refresh the live B265 energy and join the residual

Freeze 2026-12-04 KST from `680039a2c37e6357755ba76ebc02df75f1e12373`
before building the live-chain driver. Use the pinned B219 prepared
inputs and B170 normalized targets for the 32 independent token pairs.
Use B265's ordinary N8192, Q0/Q1, P0 and same realized B and C
producer bank per draw. B processes 32 real queries per slot period.
C packs queries 0–15 and 16–31 into real and imaginary parts and
keeps its shared-head producer. Both produce an original Q1 residual
and Q0 energy without decrypting or re-encoding either output.
[B265 measured producer](265-paired-transport.md) ·
[B267 ingress](../handoffs/b265-normalization-ingress.md)

## Refresh and consumer

Only the energy enters the stock Lattigo v6.2.0 refresh stages.
Keep the actual Q0 ciphertext words and tag the clone `2^51`.
Switch to an independent iid-ternary N16384 bootstrap secret at Q0,
then run stock ratio-eight `ScaleDown`, centered `ModUp`, CtS, the
executed polynomial with inverse correction, and StC. Use public
`CtS` factor one and `StC` factor `2^55/(8*2*ΔE)` where
`ΔE = 7*2^102/q1` is the original chart scale. Verify the lifted
normalized coordinate and the returned energy in the original
units. Both layouts are refreshed with the same cap-checked bank.
Use packed `LogSlots=12` in the larger ring. A 4096-slot producer
has a subring embedding in that ring. Stock CtS may repack its
coefficient halves into one full-size real ciphertext. This is
separate from splitting the application lanes after StC.

Choose the fixed native profile from the public B268 scalar screen
before any live draw. Rank the full Q7 candidates by the screen's
actual polynomial error and then by key material for candidates
meeting the clear budget. Score the same B and C chart vectors in
their existing formats. If every clear numerical gate rejects, one
prospectively declared diagnostic may still localize a failure and
cannot qualify as an admitted configuration. Disallow sine-only
promotion because of the independently checked B267 counterexample.
Record the actual ordered exact Q/P, polynomial and caps. Fresh
up-switch is capped at Q0, return switch at Q1, low dense-to-sparse
at Q0 and sparse-to-dense at full boot Q. The return target is the
same original N8192 secret embedded in N16384 key arrays. Do not
issue upper return rows. Price the full realized stock bank before
issuance and stop above 8 GiB of expanded coefficient material.
No deployment security or eligible performance claim is in scope.

The bootstrap keeps Q2–Q7 for the consumer in N16384. Use the
archived B170 degree-15 Chebyshev inverse square root with public
chart `y=(v-9/64)/(7/64)`. B needs one real evaluation. C uses a
single conjugation and one paid scalar-rescale level to split its
application lanes, then two real evaluations. Balance the B prefix
by dropping the unused level. Use the pinned feature weights
`gamma[f]` at Q2, and bring the weighted inverse back at Q1.
To join C's packed inverse and original residual with one return
per arm, use the two products
`(r+conj(r))*(g+conj(g)) - i*(r-conj(r))*(g-conj(g))`.
The unscaled expression is four times the two independent lane
products. Encode C's weights at Q2/4 to preserve the same final
scale, count the extra conjugations and reuse degree-two addition
before final relinearization. B uses ordinary multiplication.
Both outputs must represent `gamma[f]*residual/sqrt(v)` at N8192,
Q0 and retained 4096-slot formats, with a common output scale
`2^91/q1`. This C path is a paid split control. No claim of beating
a native lane-aware DuetFHE bootstrap follows here.

## Measurements and acceptance

One independent common-key draw qualifies the wire lineage. If both
arms pass, repeat once with fresh secrets. Measure diagnostics from
the actual ciphertexts at every boundary, including the lift carry
range, principal radius, executed EvalMod discrepancy, refresh error,
inverse error, return error and final normalized residual. Compare
every physical slot, including repeated panels. The live refreshed
energy added complex error must be at most `5e-4` relative to the
original ciphertext's trusted readout. The final complex fitted
error gate is `5e-4`, and the component error gate against the full
B170 model is `2e-3`. Split, inverse and join errors are observable
diagnostics. Refuse nonfinite states and malformed metadata. Record
the first failing stage and retain the raw receipt. A failed energy
gate cannot qualify a downstream output. Trusted decryption supplies
checks only and makes no execution decisions beyond the declared
gate. Include stage CPU and full allocated key/DFT sizes as local
diagnostics, with generation, guard readout and online intervals
distinguished. Archive the joint recorded exposures and identify
the measured ring and exact build. [Lattigo v6.2.0 bootstrap](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go)

### Native selection after the public screen

The least measured finite scalar error comes from nominal degree
64, three double angles and a degree-seven inverse. Of the Q7
profiles using those coefficients, the one-group transforms give
the lowest expanded key coefficient storage. Their F44 and F48
geometries tie on storage. Use F48 for the live diagnostic to
reduce polynomial arithmetic error at that same key size. Its
realized QP exceeds the N16384 ordinary ternary guideline. Freeze
this configuration for the two-draw accuracy gate. The choice
was recorded before native key generation and cannot determine
a security or latency winner.

The first live receipt reaches EvalMod in both arms. Its
degree-64 coefficient evaluator consumes six levels, whereas
the stock configuration reserves seven for that evaluator.
Together with three double angles and the three-level inverse,
the actual output is Q9 and the reserved StC input is Q8.
Validate the actual level from the executed depths and perform
an explicit Q9→Q8 drop before StC. Preserve the failed Q8
assertion and leave the coefficient polynomial, prime chain,
key bank, transform and numerical gates unchanged.

The depth-corrected run rejects at the refreshed energy gate in
both arms. For one additional diagnostic draw, leave its
arithmetic unchanged and observe the trusted phase immediately
before and after traced ModUp. Compare its even coefficients with
the executed CtS ordering and retain the raw signed-phase evidence.
This distinguishes errors in ring switching, lift, CtS, and EvalMod
without selecting a second profile from the failed ciphertexts.
