# Batch 222 · Price a carry-only repair of the shared error

Freeze 2026-12-04 KST from `cf3be23`. B220's chart error affects
the correct field residue even without decoder wrap. Test whether the
error can be represented by a small encrypted carry without granting
a free cross-field conversion. Use the actual B220
`P=4503599627763713`, signed Hamming weight 32, and a **conditional**
absolute selected chart phase error of at most `P/6`. This bound
contains the B220 diagnostic samples. It is a public design input and
is not a sampler certificate. No cryptographic draw is part of B222.

For one selected coefficient, write `z=u₀+Σᵢsᵢuᵢ` using the
centered P-limb body and shifted mask words, with negacyclic signs
absorbed into the signed terms. Its phase is `η=z−Pk`. Direct error
bootstrapping would recover the centered integer η. Instead round
public terms to `vᵢ=round(Muᵢ/P)` for dyadic M and compute the
protected carry from their integer sum v. Check the exact sufficient
bound for `round(v/M)=k`, find an explicit narrower-grid failure
and reduce the lifted error modulo each destination field as
`z−Pk mod t`.

Screen two controls before considering a new implementation. First
test one exact function of `v mod t` in each existing small
plaintext field, over the same legal Hamming-32 domain. Demand concrete
pairs of reachable integer inputs if a function is ruled out. Then
test a single exact scalar polynomial of v in `Z/65537`, where
the declared signed domain is injected. Give a degree and ordinary
multiplicative-depth floor using actual reachable plateau points.
This assesses a universal scalar carry, with independent exact affine
input synthesis granted. Separate alternate bit planes, functional
bootstrapping and narrower per-public-mask specializations. Finish
with the smallest credible next mechanism. Do not expand the failed
serial CMux into a full workload.

## Frozen Lean statement

`Mollu.CarrierCarry.rounded_carry_interior` uses explicit integer
hypotheses `0 < p`, `0 < m`, `z = p*k + eta`,
`6*|eta| ≤ p`, `2*|p*v − m*z| ≤ width*p` and
`3*width < 2*m`. Its conclusion is `2*|v−m*k| < m`.
The caller establishes the aggregate rounding premise by triangle
inequality over the public terms. The conclusion places v strictly
in the unique nearest-integer cell for k. The statement does not
give a primitive for evaluating the carry in an encrypted circuit.
