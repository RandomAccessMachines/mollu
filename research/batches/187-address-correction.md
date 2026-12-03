# Batch 187 · The guarded gain chart covers the transported modulus

The actual B178 integer phase gate gives **exactly the same
admitted address sets** as B184's ideal final-round model on
all 264 frozen lanes. The six-layer field chart therefore
retains its conditional clear output pass on the transported
grid. The remaining work is to compute those addresses under
encryption within the total budget. [Frozen protocol](187-address-correction-spec.md) ·
[Exact receipt](../../benchmarks/batch-187-address-carry-screen.json)

## Quotient and carry

Let `M=131072` and `d=15360`. The low modulus is
`q'=Md+1=2013265921`. For the exact centered residue `r`,
the difference between `r/d` and `Mr/q'` is `r/(dq')`,
whose magnitude is less than `1/(2d)`. Every non-midpoint
is at least `1/d` away from a half-integer. At a midpoint
the perturbation moves toward zero. Rounding `r/d` with
ties toward zero therefore computes the correct address for
each centered residue.

For an unwrapped phase `R=dC+V`, with `0≤V<d`,

```text
MR/q' = C + (MV−C)/q'
nearest(MR/q') = C + [2(MV−C)>q'] .
```

B178's weight and centered input bound give
`|R|≤115(q'−1)`. Over that range the fractional term is
strictly between −1/2 and 3/2. Since the denominator is odd,
the threshold has no tie. Its dependence on C is monotone.
The exact screen checks the extremes and transition of every
one of the 15,360 remainder classes. Only 229 remainders
(7,566 through 7,794) can require the quotient-dependent
comparison. In the canonical interval the only such remainder
is 7,680. At unwrapped phase `4026539521`, simply rounding
`R/d` gives 262,145, while the exact address is 262,144.
The witness is off the midpoint and lies within the admitted
phase-lift range.

Integrality reduces the final comparison to
`V > 7680 + floor(C/131072)`. Writing `C=131072h+r`
with `0≤r<131072`, the original inequality is
`2·131072·(V−7680−h)>2r+1`. Its right side is between
1 and 262,143, so the inequality holds precisely when
`V−7680−h≥1`. The signed quotient `h` lies between
−115 and 115. Both comparer operands fit within 14
unsigned bits. The endpoint and transition replay checks
31,178 cases across the 15,360 remainder classes.

Split each public mask term by d. The encrypted analogue
would compute one linear quotient sum A and one linear
remainder sum B. The latter is bounded by 3,532,570 before
computing `(carry,V)=divmod(B,d)` and adding carry to A.
The exact public test matches this decomposition to literal
phases on 32 synthetic block-binary inputs, including 24
outside the centered range. An actual protected computation
still owes the small division, quotient comparison and
output to the field chart. The possible address dependence
is secret, so the comparison cannot be skipped through a
public branch on the plaintext remainder.

## Actual chart compatibility

For each F40 word, the `2^-19`-turn envelope about
`F40/2^46` gives integer endpoints at q'. The address
sequence is monotone with increments of zero or one, since
`M<q'`. The exact image of each interval is therefore the
consecutive set between its rounded endpoints. On all 264
lanes these sets equal the already verified B184 sets.
There are 128 one-address lanes and 136 two-address lanes,
covering 391 distinct head/cells. The two earlier head-two
collision cases now have admitted sets `{263,264}` and
`{265}`. The earlier gain chart passes all 2,112 clear
feature checks and retains maximum error `2.979316e-4`
under the independent per-lane envelopes.
[B184 fixed chart](184-periodic-state.md) ·
[B178 encrypted phase](178-module-sign-return.md)

An additional one-cell uncertainty in either direction
already conflicts with the head-zero contract. At this
period, the actual sets for `(235,119)` and `(17,53)` are
`{233,234}` and `{235,236}`, with nonoverlapping
accepted F62 bands separated by 242,341,616,291,780
integer codes. Adding one cell below both sets collides
at 234, and adding one above both collides at 235.
These intervals are obtained from the pinned values with
`Gap.code_interval` in the B184 replay. Uniform one-cell
rounding slack would require a different output contract
or a mechanism that preserves more input information.

The result gives an exact interface for the next encrypted
work. It neither issues a protected key nor measures
latency, storage, or noise of the proposed divider.

```sh
python3 -B -m experiments.address_carry_screen |
  diff - benchmarks/batch-187-address-carry-screen.json
```
