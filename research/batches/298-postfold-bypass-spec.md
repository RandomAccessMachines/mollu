# Batch 298 · Bounded post-fold T1 correction

Archive the frozen local preflight and its independently reviewed
support on 2026-12-04 KST, from public `52ad30d8b575d02421aa472984b9453c0ca385b8`.
Use the B295 paid input chart and its B291 F24 basis. Let \(t\)
be the encoded T1 word divided by \(2^{24}\), before the public
shift. Set \(w\) to the signed stored T2 word. Reconstruct the
normalized stock powers \(x=(1,T_2,T_4,T_8)\) by the original
rounded square and prime drops at Q13, Q12 and Q11. Keep the
stock scales and check centered headroom.

Allow an arbitrary deterministic common post-fold value \(g(w)\)
in \([-1,1]\). Test \(z=g(w)+tB(w)\), first for a constant B, then
for \(B(w)=x^{\mathsf T}\beta\) with arbitrary real coefficients.
The folded value can use the full specified range at each w. The
corrected z must remain in \([-41/64,41/64]\) and the exact F40
polynomial must approximate \(8/\sqrt{9+7e}\) to absolute error
at most \(1/2000\). Use the B295 exact target separation and a
directed derivative enclosure to check whether the common
coefficient at the collision must exceed 13 in these T1 units.
At carry 16 and energy zero test the global constant against
the range bound of 2.

The original affine-weight search proposed support from 99 probes
at the 33 carries and energies −1, 0 and 1. Archive its four
outward witnesses unchanged. The table gives the numerator of
each post-fold boundary y on a denominator \(2^{30}\).

| Carry | Energy | Side | Numerator |
|---:|---:|---:|---:|
| 3 | −1 | +1 | −681142147 |
| 9 | 1 | −1 | 680532582 |
| 13 | −1 | +1 | −681142147 |
| 16 | 1 | −1 | 680532582 |

Verify each boundary within the F40 chart and outside the allowed
output interval in the claimed direction. From each derive the
necessary inequality \(s\,t\,x^{\mathsf T}\beta\le1+s,y\).
Reconstruct positive rational weights whose combination of the
four signed feature rows equals the collision feature vector.
Require the combined upper bound to be below \(13/4\). A floating
solver supplied the support and contributes no exact proof premise.

Stop this interpretation of a single post-fold product if the
exact bounds contradict. Other features or shifts of T1, extra
products, a different folded range or F40 chart, and encrypted
execution remain separate. Issue no key and collect no timing.
[Prior obstruction](297-cubic-dual.md) · [B295 word collision](295-power-collision.md)
