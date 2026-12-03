# Batch 125 · Exact single-phase bundle statements

Frozen 2026-12-03 KST before Lean proof development. Let a
shared torus code be `m ↦ a m/d mod 1` with integer `a`,
positive integer `d`, and `a,d` coprime. A field of prime
order `p` reads a single public integer scalar `u` times
the phase. Exact coverage of all message words at a usable
nonzero field scale implies the relation already at `m=1`.
Write it as `p·u·a = d·(k+p·n)` for integers `k,n` with
`p∤k`.

1. `field_divides_carrier`. Under these hypotheses, prove
   `p ∣ d` and `d ∣ p·u` over the integers.
2. `two_field_exact_read_lower_bound`. For two distinct
   primes `p,q` with their own such reads from the same
   coprime numerator and denominator, prove `p·q ∣ d`
   and `p·q ≤ |p·u_p|`, `p·q ≤ |q·u_q|`.

The normalized noise term multiplies a perturbation of the
shared phase by `|p·u_p|` before adding later error. The
usual bundle code has `a=1`, `d=p·q`, and `u_p=q`, `u_q=p`
and exactly attains that bound for both fields. The theorem
is scoped to one exact rational phase and scalar-only reads.
Approximate encodings, several phases, refresh, and other
error corrections are outside its interface. This is a
noise multiplier lower bound, not a failure rate or a
lower bound on overall FHE work.
[Bundled coefficient application](124-bundled-coefficient-fields.md)

Both statements are kernel-checked in `LinearPhaseBundle.lean`.
Primality separates the usable residue from its carrier. The
coprime numerator cancels from the divisibility of `p·u·a`.
For two fields their distinct primes are coprime, so their
product divides the common denominator. A zero read factor
contradicts the nonzero payload residue. Integer divisibility
then gives the absolute bounds, including negative factors.
[Lean implementation](../../Mollu/LinearPhaseBundle.lean)
