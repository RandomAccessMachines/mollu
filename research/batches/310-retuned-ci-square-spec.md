# Batch 310 · Qualify a CI control for the live score square

Frozen on 2026-12-04 before native execution. Compare against the
contract of the [masked field square](307-masked-score-square-spec.md).
One client fills the same N4096 real slots, runs the same two learned
layers and returns the ten original integer scores and the square of
the first-two raw-score contrast. The evaluator computes that square
while the two scores are still encrypted. The trusted client rounds
the three frames' completed outputs only after evaluation.

Keep the [B305](305-ci-recenter.md) public score centers and the
standard CI codec. Choose input scale `2^44` to allow for amplification
by the extra square. Use the existing 58-bit Q0 and order the primes
`(288230376150876161, q_square, 17592185438209, 17592186028033)`.
Remove the last two primes after the original first and second layers,
respectively. For `q_square` screen exactly the largest NTT-compatible
prime of each width in the roster
`(2251799813554177,4503599627124737,9007199254429697,18014398508400641)`.
The NTT order is 16384. There is no P basis or evaluation-key bank.

The two public calibration panels are B305-style deterministic
full-width synthetic inputs on the domains `mollu/b310/square-a/v1`
and `mollu/b310/square-b/v1`. Take the nearest integer to the mean of
their square means, breaking a positive half toward the greater
integer, as a single common public square center. At the actual
output scales encode the clear centered ten scores and cleared
square on every candidate's full ring. Select the first width whose
largest integer coefficient in these two panels for all eleven
outputs is at most `3Q0/8`. This tests clear coefficient headroom.
The choice is completed before sampling any evaluation masks.

Copy and project the ten original ciphertexts from level one to Q0
without a new rounded division. The contrast uses the original two
live encrypted heads at level one, restoring the public score-center
difference `206`. Use the degree-eight keyless square, subtract the
constant square center in the pre-rescale encoding, and take the
remaining `q_square` rescale. Transit the squared output in a separate
tight degree-eight Q0 frame. Restore the square center in the trusted
decoder. Bind the plan's public scale and centers to all three frames.

After selection use four independent fresh client draws on B301's
full confirmation, pilot and synthetic mix, and two on B303's
fixed full synthetic warmup. Check every hidden, original score,
restored margin and final squared slot and all actual frame lengths.
The original and contrast gate is at most `0.25` complex error plus
correct integer rounding. The square gate requires strictly less
than half-unit complex error and correct rounding. Keep every test
draw and all square observations. The CI operation represents a real
square, while BGV computes a field square and recovers its integer
value at the trusted output on the declared domain. These paths share
the intended integer release. A live substitution requires a common
semantics for the subsequent consumer.

A qualified profile is eligible for a future bound CPU comparison
against retained BGV on this whole workload. Current evidence targets
qualification, actual wire shape and numerical behavior. Peak memory,
uniform precision, setup sensitivity and matched security remain open.
