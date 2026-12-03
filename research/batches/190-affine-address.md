# Batch 190 · Prepare one affine high-bit address

The guarded gain admits a public 35-bit torus representation.
It combines the high quotient and low carry before digit
extraction and supports a depth-six scalar readout in the
existing value field. Exact arithmetic verifies the frozen
clear output. The coarse modulus drop and one-rescale-per-layer
extraction schedule miss their respective gates. The next candidate must
pay for the high-17 extraction and field return.
[Frozen protocol](190-affine-address-spec.md) ·
[Exact replay](../../benchmarks/batch-190-affine-torus-address.json)

## Prepare the torus word without a character tree

Use the 16-unit rounding guard from B188, with reduced
divisor $D=960$ and address period $M=131072$. Split
each public reduced coefficient $v$ into $DC+γ$.
For a full phase, let $A$ and $B$ be the selected
integer quotient and remainder sums. For any public
$(k,m,b)$, take the following word under the same secret.

~~~text
p = 2^k
W = pA + m(B+D/2) + b  (mod pM)
high17(W) = A + floor((m(B+D/2)+b) / p)  (mod M)
~~~

Assign $pC+mγ$ to each public coefficient and add the
constant $mD/2+b$ to the body. This places the high
quotient and remainder in one phase. Centered nearest-even
splitting is odd, as is the grid rounding. The
coefficientwise map therefore commutes with the sign
change in negacyclic sample extraction. The Euclidean
control fails oddness. With $k=26,m=69905$, the mapped
words for public inputs 16 and −16 sum to −64.
The signed split passes 64 exact coefficient fixtures
and 3,736 wrapped contributions, with the source
dimension 1,024 and the B178 receiver's one-of-three
shape. These are synthetic coefficient checks.
Both word widths fit the pinned uint64 torus layout.
The 35-bit embedding multiplies the word by $2^{29}$
modulo $2^{64}$. The three reduced coefficient pairs
still use 49,152 coefficient bytes in that layout.

The 43-bit control uses $(k,m,b)=(26,69905,14720)$.
Here $mD=p−64$. For shifted remainder $B+D/2=Dj+r$,
the affine residual $mr+b−64j$ stays in $[0,p)$
over both tested remainder representations. The quotient
is exact for the earlier grid-16 contract.

The fixed reciprocal roster first passes at $k=18,m=273$,
with $b=32$ for the signed split. The argument before
flooring changes by at most $115/4096$ address units
in this remainder range. Its sufficient guard uses 475
head/cells. For (423,111), head 0, a legal signed phase
has grid-16 address 1842 and new address 1841. Both are
admitted by the refit. At $k=17$, both screened
multipliers have a legal collision at address 234 on two
head-zero cases with disjoint gain bands.

The revised weighted clear output has worst feature
error $2.979315704649×10^{-4}$ across 2,112 checks.
The existing field $t=70368744570881$ can accept the
canonical 17-bit address directly. Interpolation reproduces
all 475 assigned F30 codes with maximum polynomial degree
62, so a balanced readout still has depth six without
constructing a field character. The scalar must be made
available at the actual field key, packing and level.

## Extraction controls and next gate

Direct component rounding to a $2^{17}$-cell LUT fails.
Use the same three selected binary coordinates and body
4,049,216 in two phases, with masks zero or with entries
7,680, 7,680 and 1,072 at those coordinates. Both
phases are in the two frozen head-two guards. Correct
high bits are 264 and 265, with disjoint admissible gain
bands. Each rounded mask is zero and both rounded bodies
are 264, for both the 43- and 35-bit words. An evaluator
receiving only those rounded tuples cannot distinguish
them. This is a structural same-secret counterexample
for two legal low-phase inputs.

An aligned least-bit sign lookup also has a same-secret
collision at 1,024 cells. At head one, (259,421) and
(163,271) admit phases −47,408,640 and −12,602,864
with disjoint gain bands. Fix public body −47,416,320
and two selected bits. The respective public masks
[3,856, 3,824] and [34,809,632, 3,824] produce true
addresses 127,985 and 130,252. After alignment modulo
$2^{19}$ and nearest division by 512, both masks are
[129, 127], and the common body rounds to 768.
A common body offset leaves the two rounded tuples equal.
This rules out that independent exact lowest-bit path
without restricting joint extraction or a direct gain
function. Use the signed map in the replay to reproduce
the shifted word at each listed coefficient.

A direct exact bit extractor from encrypted secret bits
has a separate cost problem. On a legal mask subcube,
choose the same reduced positive term 960 in each
of 229 blocks. Its mapped term is $p$. The lowest
requested address bit is parity of the 229 choices.
Its unique multilinear polynomial over the odd field
has degree 229, so an ordinary binary arithmetic circuit
for that bit has depth at least eight. Grant the
remaining bits the same depth. The declared staged
eight-layer network, six readout layers and one value
product in a one-rescale-per-layer, one-P deployment
already price the first post-rescale relinearization
and ingress at 66,848,496 B, beyond B168's complete
64,493,158 B. Waiving the last rescale reduces the first
relinearization to Q13 and the partial subtotal to
58,984,176 B, leaving 5,508,982 B for the still-unpriced
digit bank, field conversion and other consumers. This
favorable model remains open. The diagnostic substitution
of B178's serial sign calls would require 4,352 calls
and about 26.21 s before paid return. That is a work
estimate from a smaller sign test with a different LUT.

The next discriminator is a batch-capable protected
high-bit extractor that distinguishes the two aliased
head-two inputs while returning an address or bit
under the actual odd-field value key. A retag alone
cannot map all dyadic words additively into that field.
The source group's order 131,072 is a unit there. Bind
the remaining conversion and key transcript before
funding the value stage. The known components include
constant-division multiply-shift, prime-power digit
removal, and higher-resolution torus bootstrapping.
Novelty concerns the guarded composition and the
sign-compatible public preparation. Encrypted extraction,
matched security and end-to-end runtime remain open.
[Multiply-shift division](https://doi.org/10.1145/178243.178249) ·
[Prime-power digit removal](https://eprint.iacr.org/2022/1363) ·
[Extended TFHE](https://eprint.iacr.org/2023/402) ·
[Independent review](../reviews/batch-190-independent.md)

~~~sh
python3 -B -m experiments.affine_torus_address |
  diff - benchmarks/batch-190-affine-torus-address.json
~~~
