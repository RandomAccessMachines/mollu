# Batch 041 choose the output basis before choosing the plaintext prime

Frozen 2026-12-03 KST, after the Batch 040 clear fit. Keep the
trained integer classifier, input domain, and all ten exact
released scores. The independent rounded ranges leave class 9
too wide for a single residue at 40,961, the only power-of-two
batching prime below 65,537 for ring degree 4,096. Classes 0–8
individually fit. Test the following unimodular output basis.

    (score_0, ..., score_8, score_9) -> (score_0, ..., score_8, sum_c score_c)

Compose this public linear basis change into the classifier's
output affine. It uses the same number of encoded coordinates
and keeps all inputs and labels unchanged. The last lane now
contains the sum of the scores. Bound it by the same exact
cycle solver on the summed coefficients, and use its own range
center. The recipient lifts the ten representative intervals
and obtains class 9 by subtracting the first nine scores from
the lifted sum. Count that work during client decode. Validate
all held-out and extremal fixtures plus a concrete collision
for the plaintext prime under an individual class-9 encoding.

## Frozen arithmetic statements

Let `liftResidue modulus lower residue` be
`lower + (residue - lower) % modulus`. This is the integer lift
of one residue into the half-open interval anchored at `lower`.
The theorem `Mollu.ScoreBasis.liftResidue_of_bounds` states that
it recovers `value` given `lower ≤ value < lower + modulus`
and `residue % modulus = value % modulus`.

Let `recoverLast modulus lower known totalResidue` be
`liftResidue modulus lower totalResidue - known.sum`.
The theorem `Mollu.ScoreBasis.recoverLast_of_total` states that
it recovers `omitted` given
`lower ≤ known.sum + omitted < lower + modulus` and congruence
of `totalResidue` to that total. The retained coordinates are
already exact integers. The omitted coordinate needs no own
short-interval condition. These statements concern exact
integer arithmetic after correct modular evaluation.

## Engineering gate

If the joint basis unlocks 40,961, screen if it allows an
exact one-limb terminal BGV or scale-invariant BFV evaluator
at degree 4,096 with the same images and class-pair packing
as the CKKS control. Check the single-coordinate 65,537 arm
at the same ciphertext parameters to isolate any benefit from
joint recovery. CKKS may use a strong lazy/no-final-rescale
schedule, including a different output basis if it meets the
same original-logit error. Record every failed correctness
profile. Equal lattice parameters can control the profiles'
exposure geometry. Concrete security, sampled correctness,
strongest performance and generalization remain separate.

The first one-limb diagnostic uses nominal Q58 and P50.
After its four final-output failures, two follow-up
diagnostics keep the same nominal 108-bit combined budget.
Use Q54/P54 to lower the switching ratio with one active limb,
and Q36+37/P35 as a two-limb shape control at the same ring
degree. Record the first decoded intermediate discrepancy.
These are engineering checks of fixed shapes, not a search
over sizes, scales or keys based on observed speed.

If neither shape passes, use the passing Batch 040 bit sizes
Q44+44/P45 at degree 4,096. This is a positive control for
encrypted output recovery with a wider ciphertext basis. It
cannot establish a lower ciphertext modulus or a speedup.
