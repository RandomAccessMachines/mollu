# Batch 027 actual centered row-mask lifts

Freeze against the Batch 026 packed scale-invariant schedule.
Keep the same Q/P, `T=114689`, compact public scale units, ring
layout, and weight and parity inputs. The intervention is the Q
representative used by each of the six reduction masks. Initial
weighting, bias, and the terminal row selection remain canonical.

For a scaled mask coefficient `b∈[0,T)`, lift either `b` or
`b-T` according to the signed interval, then multiply by
`T⁻¹ mod Q`. The plaintext multiplier in Lattigo applies T
to the operand and therefore uses the chosen lift itself.
The two lifts agree modulo T and differ by an explicit
multiple of T over the integers. Verify equal plaintext
decoding, the actual signed coefficients through the NTT
boundary, and the sum of their absolute values. This is a
conditional noise-factor comparison, since encrypted phases
can wrap modulo Q.

Use three fresh key draws. For each pair issue one packed
encrypted input, prepare it once, clone the weighted
ciphertext, and evaluate both complete reduction paths on
those clones with the same keys. Check the signed slots
after each stage against the exact weighted sum and parity
product. Record the first mismatching stage for each arm.
If the stage checks pass, verify the final row exchange,
projection recombination, and exact release. Retain both
success and failure records. No timings are taken in this
diagnostic. If the centered arm still fails, close this
lift-only change at the frozen profile.
