# Batch 311 · Isolate the CI square's final rescale

Frozen on 2026-12-04 after B310's refusal and before this
diagnostic. Use the selected B310 profile unchanged, including
its two original drops, public score centers, and square center
5,069,736. The last-prime modulus is 2,251,799,813,554,177.

For each draw, take the same evaluated degree-eight ciphertext
immediately after subtraction of the public square center at Q1.
Release it directly under its scale tag in a tight two-limb frame,
and separately apply the existing componentwise rounded drop and
release at Q0. Keep the original ten score and contrast checks.
Apply the same strict half-unit complex and correct-integer gate
to both squares. Repeat in two new mixed-key draws, one new
synthetic-key draw and one transparent mixed run with zero masks.
Do not time these diagnostics.

Let \(q\) be the retained prime and \(r\) the last prime. For
each component \(C_i\), take its coefficientwise centered residue
\(\rho_i\) modulo \(r\). Let \(U=\sum_i C_i s^i\) denote the
live phase. Substituting the componentwise exact quotient identities
gives the congruence

\[
r\,\mathrm{phase}(C_{\mathrm{drop}})
= U-\sum_i \rho_i s^i \pmod q.
\]

Check all nine component quotient identities as well as this phase
identity in the native coefficient representation. Separately compute
and decode the phase-first rounded quotient using \(\rho=\operatorname{center}_r(U)\)
under the same low scale tag. When its difference from the native drop
is nonzero, measure it in centered low coefficients and decoded slots.
The phase-first oracle uses trusted secrets. It supplies neither an
implementable correction nor a uniform precision bound.

Compare the high square against the square of the decoded complex
contrast as well as the clear integer target. A high result close to
the former that still fails the latter points to inherited contrast
error. If both high and phase-first release pass while the native low
release fails, the final component rounding alone invalidates the
current profile on the checked draw. If the high release also fails,
retention of the existing extra limb is insufficient, even if it
removes a large additional residual. A changed CKKS profile would be
a separate experiment.
