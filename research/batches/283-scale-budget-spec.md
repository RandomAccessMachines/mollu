# Batch 283 · Fixed-endpoint scale budget

Frozen after the exploratory scale relaxation and before the
tracked certificate. Use the same stock degree-28 cosine,
three double angles and F40 inverse as B282. Keep the B281
fixed primes q0=17179672577, q1=9007199253921793,
q14=562949952798721 and P=9007199252840449 at N16384.
Allow arbitrary twelve distinct compatible scalar primes
at indices 2–13. Their order is free. Compare to the same
ordinary size screen `QP<2^430`.

Require scalar input scale at least `2^24`. The inverse
keeps Q1 with scale at most `2^33`, leaving room for an
unchanged residual at `2^51` under the declared product-scale
budget. This is an imposed budget for this track. It is
not an encrypted product accuracy certificate.

For the strictly executable stock scale schedule, suppress
the distinct equality-branch promotion and relax each of its
strict scale inequalities to a nonstrict necessary guard.
Express guards in logarithms of positive exact eighth-power
ratios. Check a rational nonnegative combination that leaves
unit weights on the twelve prime logs and zero on the inverse
scale. Strengthen it by pairing lower-bound weights with
the smallest distinct eligible primes. Lower-bound the prime
logarithms by 1/256-bit rational floors certified with exact
integer powers. A counterexample to the geometry must exceed
the exact budget even after those directed relaxations.

Use an existing B278 actual guard replay as an additional
algebraic check on the extracted monomials. Equality-branch
scale promotions, different fixed primes, different circuits,
and a changed residual handoff are outside the certificate.
This batch issues no keys and establishes neither numerical
precision nor cryptographic security.

[B278 scale order](278-short-scale-spec.md) · [B281 basis](281-wide-energy.md) ·
[B282 native precision rejection](282-fresh-scalar.md)
