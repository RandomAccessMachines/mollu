# Batch 281 · Wider producer under the same scalar schedule

Frozen on 2026-12-04 KST from 3fad2f1. B279's residual and
ScaleDown admitted both arms, but the actual pre-fold phases
missed the original chart gate even with an ideal fold.
Keep the source N8192, original B265/B271 B/C prepared operands,
scales, operations, and original prepared/model references.
Use q0 = 17179672577, the unchanged q1 = 9007199253921793,
q2 = 1099511922689, and P0 = 9007199252840449. Compare the
same 5e-4 residual and chart gates, including off-support
coefficients and the original Euclidean gate for paired C.
Reproduce B279's diagnostic boundaries and exact ideal
automorphism fold. Preserve full signed int64 coefficient
words. The larger q0 cannot use B279's int32 archive format.

Retain the actual Q2 residual and form the Q1 energy-rescaled
copy with frozen k = 741451. Keep the Q1-diagonal encoding
scale 2^19 and the original Q0 feature fold and centered chart.
The common effective square scale is D = 2^51*k/q2 and the
Q0 chart scale is 7*D^2*2^19/q1. Retag a strict clone to 2^30
and LogSlots4 with no coefficient changes. Require stock
ratio-eight ScaleDown to double every NTT word and establish
scale 2^31 at Q0. Verify the exact centered phase and principal
radius below q0/8. Hold the 5e-4 gates fixed.

This q0 is the largest prime below 2^34 congruent to 1 modulo
32768. Its candidate N16384 high CtS-only prime is the largest
such prime below 2^49, 562949952798721. The other high primes
are the q1 and twelve narrow B278 scalar limbs and the original
P0. Verify the exact QP product is below 2^430. With the next
35/50 nominal pair the analogous product exceeds 2^430.
These are parameter screens and projected CtS prices.
Only the N8192 producer, its three Q levels, and safe entry
are executed. No high ring conversion, high bank, refreshed
stage, latency comparison or matched security claim.

Run one fresh paired draw. Draw again only if both pass.
Use one cooperative CPU, GOMAXPROCS=1, GOGC=100,
GOMEMLIMIT=2500MiB. Reuse B279's actual serialization and
reloading contract. Report the interpreted coefficient
widths and actual serializer bytes separately. [B279 negative](279-reduced-energy.md) ·
[B278 scale and CtS boundaries](278-short-scale.md)
