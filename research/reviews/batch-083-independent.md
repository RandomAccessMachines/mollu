# Batch 083 independent review

## Frozen statement and encrypted interpretation

The frozen definition forms one weighted output row in a normed
field. Expanding the two sums factors each term as
`a[j]*x[j]*(rOut-rIn[j])`. The triangle inequality and
multiplicativity of the norm give the displayed weighted bound.
Adding a common displacement preserves every difference. I compared
the three declared interfaces with the archived Lean source and
exhaustively checked all 6,561 two-entry assignments over
`{-1/3, 0, 2/3}` using rational arithmetic. These interfaces apply
equally to real and complex slot operands. [Frozen statements](../batches/083-commuting-rms-affine.md) ·
[Lean definitions and proofs](../../Mollu/CommutedRMS.lean)

When the scalar is constant over the input columns and output slot,
the ordering difference is zero. A constant error in that scalar can
still affect both compared outputs by the same amount. A public bias
also needs separate handling. For `A(x)=x+1`, `x=0` and `r=2`,
`r*A(x)=2` and `A(r*x)=1`. The two studied public maps use purely
linear weights. The conditional bound concerns the same decoded
operands in both expressions. It leaves CKKS rounding, independently
encrypted operands and absolute inverse-root accuracy for other
evidence.

The input repeats every 64 slots. Successive power-of-two rotations
sum each full period before evaluating a scalar inverse root. The
candidate's attention map occupies level 13 and its W1/W3 map level 7.
Each map uses a lower-prefix view with a private metadata copy and an
out-of-place result. The corresponding root ends at level 12 or 6.
The map rescales to `2^34/64`, and the root uses `64*q` for the prime
removed by their product. That product restores scale `2^34` at levels
11 and 5. The tested schedules have 19 and 17 input-to-output levels.
The two-level difference follows from this schedule. Minimum depth,
runtime and backend refinement require separate evidence.
[Encrypted schedule](../../experiments/quantized/stories_commuted_rms_test.go)

## Comparison and cost accounting

The separately labeled diagnostic uses one P in both arms. The
shorter Q list moves the two adjusted square primes to positions 11
and 17 and has eighteen terms. It requires fresh encryption in each
ordered Q basis. The runner lifts one ternary coefficient secret to
both bases and checks exact agreement on the shared NTT/Montgomery
limbs. The two ciphertext digests differ within each token pair, and
each is checked against mutation after evaluation. This is the same
clear input and same coefficient secret across profiles, with fresh
encryption and key issuance in each profile. [Diagnostic runner](../../experiments/quantized/stories_commuted_layer_campaign_test.go)

The independent expected Galois cap counts are six at level 18 for
the sequential RMS or level 16 for the commuted RMS, eight at level
13, one at level 1 and two at level 0. The relinearization cap drops
from level 19 to 17. Applying the serialized native one-P geometry to
that union gives the following forecasts. Process peak RSS is a
separate measure. Concrete security equivalence remains open.

| One-P plan | RNS rows | Coefficient key bytes | Serialized key bytes | Prepared coefficient bytes | Max log₂(QP) | Request bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Sequential | 250 | 2,301,624,320 | 2,301,707,262 | 436,207,616 | 749.41282 | 10,486,382 |
| Commuted | 236 | 2,027,945,984 | 2,028,019,902 | 452,984,832 | 681.41369 | 9,437,774 |

The response remains 524,606 bytes, giving 9.52% less combined
request-and-response storage. The prepared payload increases by
16,777,216 bytes because W1/W3 moves up one level. Per-arm caps and
serialized closure are checked separately from timing. The commuted
predecessor includes W1/W3, so its isolated span has a different
operation boundary from the sequential predecessor.

The first diagnostic process stopped after issuing the first pair of
key banks, before an encrypted evaluation. Its size assertion counted
the removed coefficient words, `2*2*N*8`. The pinned serializer adds
an eight-byte vector length per limb, so removing two limbs from each
of the two polynomials saves `2*2*(N+1)*8 = 1,048,608` native wire
bytes. The correction concerns request accounting and leaves the
circuit and numerical gates fixed. The interrupted receipt already
matches the independently reconstructed key and prepared geometry.
[Interrupted receipt](../../benchmarks/batch-083-commuted-layer-wire-assertion.json) ·
[Interrupted process](../../benchmarks/batch-083-commuted-layer-wire-assertion-process.json) ·
[Matrix serialization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/utils/structs/matrix.go) ·
[Vector serialization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/utils/structs/vector.go)

## Encrypted diagnostic disposition

The corrected attempt recorded all 32 evaluations under two
independent key draws. The exact key and prepared geometry in the
table matched both draws, and the revised request sizes matched
every pair. All recorded results had the expected level-zero,
degree-one, 256-slot, scale-`2^34` representation. The sequential
control passed 15 of 16. Token 0 first failed before the residual
at an FFN error of `5.1561e-4` in the second draw. The commuted
candidate passed zero of 16. Its first failure occurred at the
attention residual in 13 samples, the gate in one and the FFN in
two. The largest candidate attention-residual and final physical
errors were `6.7918e-4` and `3.4003e-2`. The Go process exited with
code 1 and no timing followed. [Qualification receipt](../../benchmarks/batch-083-commuted-layer-qualification.json) ·
[Bound process](../../benchmarks/batch-083-commuted-layer-qual-process.json) ·
[Replayed diagnostics](../../benchmarks/batch-083-commuted-layer-replay.json)

The first inverse-root error stayed below `2.619e-5`. At each sampled
token I multiplied twice that token's observed root error by the
largest public row sum `Σ_j |a[i,j]*x[j]|` using the clear input (x).
The largest resulting ideal-input commutator estimate was `2.786e-5`.
For token 511's largest residual, the corresponding estimate was
`1.687e-5` against an observed `6.792e-4`. These estimates use the clear
input and the observed scalar errors. The combined residual also
includes the encrypted input, affine map, product and residual
rounding. The next useful attribution check would decode the affine
branch at `2^28` and the product before adding the residual. The
current two-level schedule misses accuracy even before considering
any performance target.

I checked the exact process and executable hashes, the launch and
finish bracket, both alternating pair orders, 32 distinct initial
ciphertext digests, fixed wire sizes, actual cap unions and serialized
byte geometry against the archived qualification. I also verified the
available original-model denominator energies against the pinned
fixture. The archive uses macOS ARM64 and Go 1.25.2. These were offline
replays and source checks.
