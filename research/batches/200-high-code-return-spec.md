# Batch 200 · High-code return to the CKKS consumer

Freeze 2026-12-04 KST from `3b25f4b`. Test the
B197 two-pair return at the B199 high-code unit
scale $S=2^{48}$ over the torus $T=2^{64}$.
Use the first five primes of B168's shared-power
arm for $Q$ and its original 16,384 ring degree.
The residual and value consumers follow B192.
The comparison is against B168's complete 64,493,158 B
bank and the B197 replacement allowance 17,960,822 B.

Screen these two component maps on centered
representatives, followed by the fixed CKKS scale.

1. Apply $\operatorname{RN}(Qx/T)$ and use $\Delta=QS/T$.
   Check the source phase relation modulo $Q$ with nonzero
   source carries. Then grant exact tap isolation and
   test the gain square and multiplication by 1 at
   value scale $2^{34}$ under the actual Q4 prefix.
   Post-product rescale consumes the fifth prime.
2. Apply $\operatorname{RN}(2^{34}x/S)$ and use
   $\Delta=2^{34}$. Preserve the source phase relation
   before decoding, including wraps. Test equal torus
   phases with different integer lifts and independent
   binary source keys with exactly valid masks.

The exact implementation builds two degree-512
pairs with three shared masks each, signed convolution
and neighbors outside the four desired taps.
Record carries and deviations for each tap. The
native CKKS experiment grants their slot placement
and checks scale capacity in four slots, including a
constant-slot square and value product. Use a fresh
correct-scale CKKS arm with the same input projected
to those slots. The thresholds are $1.7\times10^{-6}$
on gain and $5\times10^{-4}$ on each declared product.
Label a granted boundary and a synthetic probe as such.

For scalar polynomial normalization under the
second lift, exercise the explicit admissible
turns $-4$ through $4$ and both quarter-scale signs.
For any odd or general real polynomial, apply
the sign-change bound on the corresponding normalized
inputs. A budget comparison grants one rescale
per multiplicative layer and the B192 one-P,
one-stored-polynomial-per-row key geometry. Distinguish
scope from restricted realized carry distributions,
preprocessed normalized decryption, different
transformations, and routes without the gain square.

Freeze the Lean statement that if the centered
coefficient at modulus $q/d$ is bounded by $q/(2d)$,
then decoding with a product scale
$(q\cdot S/T)\cdot V/d$ has absolute value at most
$T/(2SV)$. The square uses $V=qS/T$.
All scales and moduli are positive and the result
concerns the constant coefficient, hence the mean
of the real slots at the same scale. The native
coefficient reconstruction validates this scope
separately from ciphertext refinement.

The nearest baseline is PEGASUS repacking and Fmod.
Those phases and their keys are distinct from
ordinary modulus switching and rescaling.
[PEGASUS §III-D](https://eprint.iacr.org/2020/1606.pdf#page=6) ·
[B197 pair geometry](197-shared-mask-cohort.md) ·
[B199 native high-code control](199-low-code-rotation.md)
