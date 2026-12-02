# Batch 063 independent review

The alternate rounding order cannot repair the archived fourth-power tensor
in any of the three fields when applied only at that tensor. The proof and
replay fix its incoming ciphertext, secret, component lift convention,
modulus, plaintext reference and scale. Each archived raw phase has a
coefficient outside the region that the proposed rounding adjustment can
move into the exact decoding window. The result is a local negative
certificate. It leaves changes to the preceding square, projections,
representation or tensor input open. No new encrypted execution was needed.
[Frozen scope](../batches/063-bgv-quantizer-order.md) ·
[Batch 060 raw observations](../../benchmarks/batch-060-rebalanced-squares-m1max.json) ·
[Exact certificate replay](../../benchmarks/batch-063-rebalanced-quantizer-check.json)

## Arithmetic and theorem

For odd Q, define `round(C/Q)=floor((C+floor(Q/2))/Q)` and put
`r=C−Q·round(C/Q)`. The representative interval is
`[−(Q−1)/2,(Q−1)/2]`, so no signed quotient is a half-integer. Moving the
integer `T·round(C/Q)` out of the nearest-integer operation gives the exact
difference `round(T·r/Q)`. For the odd T in this comparison its magnitude
is at most `(T−1)/2`. Negacyclic coefficient convolution gives the raw
degree-two phase correction cap `B=((T−1)/2)(1+H+H²)` for secret coefficient
norm H. With `H≤8192`, this cap includes the full support of the sampled
ternary keys. The signed exact replay covers 63,503 combinations of odd
moduli and raw component coefficients.
[Exact quantizer replay](../../experiments/rebalanced_bgv_replay.py)

The Lean theorem assumes an odd positive ciphertext modulus `q`, a positive
coprime plaintext modulus `t`, a canonical expected coefficient `0≤m<t`,
`2|d|<q`, `|δ|≤B`, and the strict gap `q+2t(B+1)<2t|d|`. Its conclusion
precisely excludes coefficient equality after centered decoding. An exact
decoded value would make the removed multiple of q divisible by t, since
the remaining uncentered terms are `m+t(d+δ)`. Thus the chosen representative
would be `m+t(d+δ−qk)` for an integer k. A centered d is nearest to zero among
its q-shifts. The triangle inequality bounds `|d|` by `|d+δ−qk|+B`. The
centered decoded interval and `m<t` then contradict the strict gap. This
argument covers either sign of d and corrections that cross the midpoint.
Full-vector exactness entails coefficient exactness because the public
scale is a unit and the plaintext NTT is invertible. The theorem holds for
an arbitrary correction within the phase bound. It takes the connection
from component rounding to that bound as a premise.
[Phase theorem](../../Mollu/BGVPhaseCorrection.lean) ·
[Centered decoder theorem](../../Mollu/BGVDecode.lean)

I independently checked 53,830 finite coefficient exclusions at small odd
moduli, including 6,528 comparisons where the physical correction crosses
the midpoint. I also rechecked the applied Batch 060 two-drop proof and the
new phase-correction theorem with the pinned Lean import and `#print axioms`.
Both use only `propext`, `Classical.choice` and `Quot.sound`. This review
did not run the complete Lean gate or independent kernel checker.
[Two-drop statement](../../Mollu/BGVTerminalDrop.lean)

## Source correspondence and a midpoint caveat

In Lattigo 6.2.0 the scale-invariant tensor extends the centered input to
its internal multiplication basis, forms the three component products,
reduces each by Q, and multiplies the lifted quotient by T. The internal
three-prime product J is disjoint from Q and lies between `2^182` and
`2^183`. It is large enough to hold the signed quotients here. The
expected encoded coefficient in the Batch 060 inspection uses the same
metadata as the actual tensor phase. Its archived maximum comes from an
exact integer CRT reconstruction. The diagnostic helper
`PolyToBigintCentered` subtracts Q at `floor(Q/2)`, whereas the theorem's
canonical representative retains that positive endpoint. The replay
requires `2D<Q` for every archived maximum D. That strict check excludes
the helper's noncanonical `−(Q+1)/2` endpoint in these inputs.
[Pinned quantizer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1050) ·
[Pinned integer CRT inspector](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ring.go#L469) ·
[Measured phase inspector](../../experiments/quantized/stories_ffn_wide_bgv_test.go)

The frozen small cap B requires the exact centered component quotient
specified in the protocol. The pinned basis extension estimates its CRT
carry with a sum of binary64 residue fractions. I reproduced a boundary
case in the actual Q basis. For the input `floor(Q/2)`, the offset used by
the centered basis extension is `Q−1`. The normalized CRT summands have
numerators `3259937226139394`, `481797565759178`, and `236610187041333`,
in the archived prime order. Their exact sum has floor 1 and the binary64
sum is `2.0`, permitting the returned lift to be one Q below its canonical
value. This is a source-arithmetic fixture. It does not identify such a
boundary coefficient in the encrypted measurements.
[Pinned binary64 carry](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go#L550)

The negative decision also survives that one-unit coarse quotient ambiguity
with the same initial lifts and ordinary modular arithmetic. Conversion,
division and addition with three normalized fractions give an absolute
error less than `2^-47` in their binary64 sum. In each centered basis
extension from Q the returned lift is therefore canonical or differs by
one Q. Such input lifts have magnitudes below `1.5Q`, giving a raw component
magnitude below
`(9/2)NQ²`. The actual coarse quotient lies below `2^166` in absolute
value, far from the internal J midpoint. The quotient's shifted CRT
fraction in the final extension is near one half, so binary64 error
cannot change its carry. Allowing a one-unit error in the coarse quotient
adds T to the per-component adjustment cap. The widened physical bound
`B′=(floor(T/2)+T)(1+H+H²)` is at most `30524756081145470977`.
An independent integer emulation checked 168 signed cases at the realized
moduli, including the binary64 boundary.

The native decode at level two also uses this binary64-based extension.
Its representative can differ by one Q from exact centering and then has
magnitude less than `3Q/2`. The same triangle argument applies whenever
the native residue equals `m mod T`, since the total removed quotient
must still be divisible by T. Its conservative exclusion is
`3Q+2T(B′+1)<2TD`. The widened strict gap remains above `4.325×10^56` in
all three archived lanes even with both allowances. This supplementary
calculation keeps the initial lifts fixed and uses the modeled word
arithmetic. It is separate from the frozen Lean interface. Full
NTT/backend refinement remains open.
[Pinned multi-limb decode](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L412)

## Exact replay and disposition

I reproduced the recorded 30 stage shapes and their gate outcomes from the
Batch 060 receipt. Every projected branch passes its gate and both first
square stages. Each raw and relinearized projected fourth-power stage then
has all 8,192 slots wrong. The fresh control's five stages pass in all
three lanes. The original raw receipt has SHA-256
`aa8b483fc417e8cf1bfd05a6d2b6b162e43bf8eedc9908f95443863b431b5f90`.
The replayed certificate matches the released JSON byte for byte. The
three strict gaps use exact integer differences `2T·D−Q−2T(B+1)` and do
not depend on a fitted error law or the sign of the recorded maximum. The
certificate uses the archived maxima and public parameters. A new
encrypted reproduction draws fresh masks and errors.
[Raw stage review](batch-060-independent.md)

The narrower rounding repair is closed for these archived samples. The
result supplies a deterministic falsification and no comparative timing,
memory or security result. It preserves the prior finite-field BGV/BFV
scaling and rounding attribution. The hypothetical one-limb wire geometry
remains only 4,096 bytes smaller than tightly packed CKKS in this model,
and no exact release reached it.
[Prior BGV and BFV arithmetic](https://eprint.iacr.org/2021/204) ·
[Matched CKKS baseline](../batches/056-matched-blocked-complex-ffn.md)

```sh
python3 -m experiments.rebalanced_bgv_replay \
  | diff -u benchmarks/batch-063-rebalanced-quantizer-check.json -
python3 - <<'PY'
from fractions import Fraction
import json
from math import prod
from pathlib import Path

limbs = (4503599627124737, 562949952847873, 562949952798721)
q = prod(limbs)
shifted = q - 1
digits = [shifted * pow(q // p, -1, p) % p for p in limbs]
exact = sum(Fraction(y, p) for y, p in zip(digits, limbs))
approximate = 0.0
for y, p in zip(digits, limbs):
    approximate += float(y) / float(p)
assert exact.numerator // exact.denominator == 1
assert approximate == 2.0
print(digits, approximate)

raw = json.loads(Path('benchmarks/batch-060-rebalanced-squares-m1max.json').read_bytes())
assert tuple(raw['q']) == limbs
h = raw['ring_degree']
for field in raw['fields']:
    t = field['plaintext_prime']
    d = int(field['arms'][0]['stages'][3]['max_centered_phase_difference'])
    b = (t // 2 + t) * (1 + h + h*h)
    assert 2*t*d - 3*q - 2*t*(b+1) > 4325 * 10**53
    print(t, b)
PY
```
