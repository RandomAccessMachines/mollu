# Batch 312 independent H47 review

H47 passes the native CI fixed-packet successor contract. All six fresh
draws returned the ten original integer scores and the additional
integer square on all 4,096 slots. The largest complex square error
was **0.0327519104** against the unchanged strict half-unit gate.
Independent integer arithmetic found zero square coefficient wraps
in all six draws. This qualifies H47 as the keyless CI arm for B313
under the frozen fixtures and output requirements.

## Exact planning

I reviewed the scout at `c83c75d3af513dde046a15c1443f9e788f551f61` and
rebuilt its two clear public panels and the separate B301/B303 fixtures
from the pinned model. I recomputed the moments directly from integer
sums, and the H47 and H48 scale schedules with exact 128-bit nearest-even
rounding. The B310 inherited-error witnesses and exact square error
fractions agree with the scout. Public selection uses only the two
frozen public panels.

The ideal CI coefficient basis has constant coefficient equal to the
mean. For the remaining coefficients, cosine orthogonality gives the
squared upper envelope `Var/2` and some coefficient with squared
magnitude at least `Var/(2*(N−1))`. A public constant shift only
changes the mean coefficient. I independently recovered the two
largest relevant lower norms, 25.43567 for an original score and
128535.45516 for the square. The exact declared-scale capacities
therefore exclude a Q0-only score frame and a two-limb square at
these tags, including the considered final-rescale alternative.
These statements concern the ideal decoding chart and the fixed
source panels.

Independent directed rational checks reproduced the minimum eligible
retained primes for both shortlisted profiles under the frozen
3/8 guard and word-size limit. For H47, original-score ratios are
bounded above by 0.000731 across all four panels. The unrescaled
square upper bounds, as fractions of the three-limb active
modulus, are below 0.375 on both public panels, 0.293688 on B301
and 0.353078 on B303. These are clear ideal-coefficient bounds.

## Native correspondence and frame costs

I audited the native freeze and compiled source
`abfb97c36fa2ebdf6f6dbad56164f35dee98bb7d`. The full ordered basis is
`[288230376150876161,557057,709314416096919553,17592185438209,17592186028033]`.
Both original divisors are dropped in order. The degree-four live
scores and restored contrast stay at level two. The ten released
score ciphertexts are independent copies restricted to level one
with their existing scale. The native regression checks 409,600
retained coefficient coordinates per draw with equal value and
independent backing storage. The degree-eight square stays at level
two under its squared tag. The public contrast shift +206 is
applied at the score scale, and the square center is subtracted at
the exact physical square scale before the trusted release adds
it back. I checked both integer offset words, the scale tags and
the frame binding to the model, centers and realized basis.

I independently reconstructed all 24,576 contrast and square slot
targets and readouts. The maximum contrast error is 6.230019e-6.
All hidden, live and projected score gates also pass. For the phase
check, I expanded the `X^j+X^(-j)` coefficient basis into degree
8192 standard negacyclic form, and checked the integer square via
modular polynomial evaluations and a CRT uniqueness bound. The
test-only verification modulus exceeds the absolute coefficient
difference bound. Every centered raw square agrees with the exact
unreduced square and center subtraction, yielding zero signed wraps.
The smallest observed centered radius divided by actual square phase
peak is 9.4503. Separately, an independent CI FFT reconstructs the
recorded square slots to about 1.07e-7. This last check exercises
binary64 correspondence on the observed phases.

The three actual frames use 14,811,168 B for the request, 1,996,832 B
for the original scores and 635,936 B for the square. The independent
bit count uses widths 58+20+60+44+44 and 32 bytes per frame, totaling
**17,443,936 B**. The retained BGV control uses 11,431,008 B under its
own provisioned basis. All six H47 fresh-client and frame checks
passed. The exposures differ even with empty P and zero evaluation
keys. The full H47 Q product is approximately 224.387 bits versus
147.456 for B309. No matched security or timing claim follows.

## Comparison disposition

The B313 frozen comparison can use these sampled qualifications.
It compares the full encrypted successor and trusted integer
output of the two actual profiles, with fresh correctness gates.
The BGV square stays in its native field and the CI square stays in
its native real representation. Further encrypted consumers need
their own semantic contract. H48 carries a bigger modeled frame
cost and has only a public scout. The keyful H44 illustration is
a plausible competing geometry that requires separate numerical
qualification, eleven relinearizations and fresh-key issuance,
transfer and security accounting. It supplies no measured
alternative to H47 at this decision.

```sh
python3.12 -B -S -m experiments.stories_b312_ci_precision_headroom --b310 "$MOLLU_B310_RAW" --verify
python3.12 -B -S -m experiments.replay_b312_native_h47 --verify
```

The independent and archived replays passed. Uncompressed native
SHA-256 is
`9016c3a1cf74d5f97720406e81e08763908180ffa6c820c3139cdfcb5404a4ba`.
The correctness artifact comes from Go 1.25.2 on Darwin arm64.
I reviewed the source and checked the archived phases and gates.
The review collected no additional native timings or keys.

[Exact scout](../batches/312-ci-precision-headroom-scout.md) ·
[Native freeze](../batches/312-native-h47-spec.md) ·
[Native receipt](../../benchmarks/batch-312-native-h47-raw.json.gz)
