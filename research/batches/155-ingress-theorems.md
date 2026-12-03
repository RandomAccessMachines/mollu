# Batch 155 frozen arithmetic targets

Frozen 2026-12-03 KST at `535b7c973c7020fa756d3f4fee2dd8b52d602993`
following the corrected bit-window calculation and before proof work.

1. `Mollu.ProjectionIngress.scaled_remainder_zero_iff` takes integers
   `d m z` and `0 < d`. It states that `(d*z) mod (d*m) = 0` if and
   only if `z mod m = 0`. Apply it to the remainder term of the
   shifted word. The even public offset is already a multiple of
   the sticky divisor.
2. `Mollu.ProjectionIngress.round_even_scale` takes integers `d h z`
   and `0 < d`. The executable equation rounds the signed integer `z`
   to the nearest multiple of the positive divisor `2*h` in units of
   that divisor, with ties to an even quotient. The theorem states
   `roundEven (d*z) (d*h) = roundEven z h`. In the producer use
   `h=2^(b−10)` for the unscaled F`b` integer and choose a positive
   dyadic `d` with `d*h=2^30`.
3. `Mollu.ProjectionIngress.depth_from_flat_interval` uses the frozen
   `RawSelectorDepth.Circuit` over `ZMod p` for prime `p`. For a
   natural interval `[start, start+count)` within `[0,p)` and a
   constant target `gain` there, with the circuit producing a
   different value at input zero, it states `count ≤ 2^c.depth`.
   The proof uses the degree bound of the existing circuit and roots
   of its polynomial minus `gain`. The finite replay derives `start`,
   `count` and the different zero value from the actual F30 table
   and report. The theorem applies to a complete interval contract.

The targets concern signed integer arithmetic, exact field
circuits and their modeled multiplicative depth. Table origin,
encrypted extraction, backend representation and security have
separate evidence requirements.
