# Batch 241 · Complete transaction with the early BGV drop

Frozen on 2026-12-04 KST after B240's encrypted pilot and four fresh
holdout batches, before collecting timings. Ask whether moving the
BGV modulus drop between the two trained nonlinear stages and then
using a keyless two-object reply produces a genuine full-transaction
speed and wire improvement. The candidate stays at N=4,096, uses the
same 147,457 plaintext field and trained integer weights, and returns
all ten scores for each of 512 encrypted queries. Its ordered Q is
`[1125899906826241, 33538049, 33292289]` with ordinary centered limb
lowering after each layer. The large surviving prime's width is 50.
The middle and last limbs are both 25 bits. The two replies combine
eight and two score columns after the final drop. The client uses the
existing signed coefficient projection and native small BGV decoder.

Keep these arms in the measured comparison.

| Arm | Executed profile | Complete frame bytes |
| --- | --- | ---: |
| A | Original two-prime, late-drop BGV with ten replies | 8,303,680 |
| B | Standard CKKS with the admitted two-object complex-paired reply | 7,243,840 |
| C | B240 early-drop BGV with its admitted eight-column reply | 6,809,664 |

The primary comparison is C/B. C/A separates the older fastest BGV
configuration from the candidate's extra early-stage basis and new
reply geometry. A/B repeats the same two controls prospectively in the
new three-arm experiment. Preserve B239's ineligibility and CI failure.
CI is outside this fixed confirmation because its compressed reply
already failed the unchanged gate on that separate campaign. The
original standard and BGV formats remain available as boundary checks.

Reuse the complete B239 timing boundary, the two fixed B047
confirmation batches and a disjoint extrema warmup for each arm.
Use twelve fresh independent blocks in orders ABC, BCA, CAB, ACB, CBA,
BAC repeated twice. Each arm independently samples the native secret
and request encryptions. Compare the per-arm sum of the two timed
transactions within each key block, retain every sample and describe
variability by process order and key draw. Key and plan preparation,
hidden/expected-score checks and exact phase replay are outside time.
Charge both ciphertext frame directions, both encrypted stages,
combining, decryption, reconstruction and final release. Keep all
existing finite gates and exact BGV integer output for both stages.
The candidate must retain the unchanged response interface and use
zero evaluation-key bytes. Keep GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=2200MiB. Reuse the existing allocator and process observer.

Require all 36 warmups and 72 timed observations to pass. A joint C/B
win requires the block-summed paired median wall ratio to be at most
0.95, every key block ratio below one, and strictly lower measured
complete wire. Process CPU, stage times, allocation volume and setup
are separate evidence. Do not make a claim about metrics not captured
by these timers, including network duration and peak per-arm RSS.
Stop on the first eligible campaign or completed numerical failure.
Allow at most three launches solely to recover operational,
provenance or isolation failures. Retain each attempted bundle.

This is a trained model comparison of two concrete native profiles.
The modulus sets and the method used to represent the output differ.
The absence of evaluation keys removes that common source of extra
exposure. The fixed symmetric RLWE profiles still require separate
security and output-release analysis. The least-residue guards and
existing wrap theorem remain conditional, and sampled exact release
does not certify the whole declared input space for all cryptographic
draws. No generic FHE or Transformer win follows from the classifier.
[Previous protocol](239-classifier-transaction-spec.md) ·
[B240 experiment](240-bgv-early-drop-spec.md)
