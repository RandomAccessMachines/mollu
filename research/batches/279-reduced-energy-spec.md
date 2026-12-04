# Batch 279 · Reduced-modulus energy producer

Frozen on 2026-12-04 KST from 20fe745. Test the original B265
prepared B/C operands and B271 paid-rescale history with N8192,
Q = (16580609, 9007199253921793, 1099511922689), and
P = (9007199252840449). Use the original sampler laws, input
encodings, residual formula, Q1 residual reply with scale 2^51,
Q1 diagonal level and scale 2^19, early energy center, and Q0
feature rotations. Compare to the original B271 prepared and
model references, including the complex 5e-4 residual and chart
gates, the off-support 5e-4 gate and principal chart (-1,1).
The resulting encrypted residuals have a changed Q basis. An
actual basis transfer from the original B271 residual is outside
this discriminating scout.

The paid integer scale-up is k=23034 on the real original
internal residual at Q2, followed by stock rescale through Q2.
Track every limb and the native scale. The effective square
input scale for both layouts is D = 2^51*k/q2, applying the
existing factor-two retag in C. The Q0 diagonal output scale
is D^2*2^19/q1. The Q0 fold multiplies the scale tag by seven.
Preserve the actual pre-fold and final centered Q0 phase arrays
as signed little-endian int32 words. Compute exact ideal
automorphism and add phases from the actual pre-fold phase to
separate fold switching residuals from preceding arithmetic.
Record intermediate complex square and diagonal differences
against plaintext maps of their actual decoded inputs. They are
diagnostic and remain separate from the original accuracy gates.

On a clone of each final chart, retag to 2^20 and LogSlots=4
with coefficients unchanged. Require native ScaleDown at ratio
eight to multiply all words by two and produce scale 2^21 at Q0.
Require every resulting principal coefficient magnitude below
q0/8 and check its exact modular identity. This metadata and
arithmetic check may run even if the chart accuracy gate fails.
It cannot qualify an inaccurate chart.

Use one paired fresh draw. Draw again only if both layouts pass
all original accuracy and strict ratio-eight gates. Issue the
serialized seeded original Q2 keys and only the necessary Q1
diagonal and Q0 fold keys. Read them back and record exact
serialized packet and bank bytes and physical diagonal arrays.
No refreshed stage, bootstrap bank, timing, or matched security
claim. Run with a one-CPU cooperative lease and GOMAXPROCS=1,
GOGC=100, GOMEMLIMIT=2500MiB. [B271 control](271-paid-scale-rms.md) ·
[B278 stock boundary and geometry](278-short-scale.md)
