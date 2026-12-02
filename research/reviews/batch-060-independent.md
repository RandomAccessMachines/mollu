# Batch 060 independent review

The rebalanced basis clears the first encrypted square in all three fields.
The projected branch first fails at the raw fourth power in every field, with
all 8,192 residues wrong before relinearization. The fresh-gate control passes
both powers. That control replaces the projected gate with a new encryption
of the known clear gate under the same key. It establishes that the incoming
ciphertext state matters and leaves the direct noninteractive path closed at
this endpoint shape. The protocol skipped the full FFN, CRT release and both
terminal modulus drops. [Frozen protocol](../batches/060-rebalanced-bgv-ffn.md) ·
[Raw receipt](../../benchmarks/batch-060-rebalanced-squares-m1max.json)

## Audited execution

I recomputed all 30 stage metadata and exactness records from the raw receipt
and checked the source, fixture and executable digests. The recorded CPU run
used Go 1.25.2 and Lattigo 6.2.0 on Darwin ARM64 at `GOMAXPROCS=2`. The source
base is `39033f990214824980e540e7ccab4ab6b0a50883`. The run uses
the first 32 frozen held-out queries and one fresh secret per field. The
projected and fresh branches in each field share that field's key and the
14 projection rotations. Both first powers are checked before and after
relinearization under a retained level of two. Their second powers consume
their own relinearized first result. The ciphertext view used for diagnosis
decrypts the actual quadratic phase, including `s²`, and stays outside the
input to subsequent operations. I reviewed the retained experiment without
rerunning its encrypted evaluation. [Runner](../../experiments/quantized/stories_ffn_rebalanced_bgv_test.go) ·
[Shared phase inspector](../../experiments/quantized/stories_ffn_wide_bgv_test.go)

| Evidence | SHA-256 |
|---|---|
| Five-file ordered source bundle | `cbe19072806908ec74103acd8e9cef7830cc11d93e163a025c1c25594df67398` |
| Retained executable | `a84afe538f689ca5b16cab8d556a11ddf1be9cc77d47bfbc08fb339ab6badb78` |
| Frozen integer fixture | `35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f` |
| Raw receipt | `aa8b483fc417e8cf1bfd05a6d2b6b162e43bf8eedc9908f95443863b431b5f90` |

The checked scales are the exact fixed points `−Q mod T`: `289996174724`,
`87068270785`, and `300204862211` in the archived field order. All stages
remain at these scales. Input and relinearized phases have degree one, and raw
tensors have degree two. In each failed raw tensor, slot zero is the first
mismatch. Its clear gate value `−503` gives the expected fourth power
`64013554081` in all fields. At the reached stop, the source has evaluated both
linear branch maps but checked only the gate output. The Go test's success
means the diagnostic recorded its prescribed outcomes.
[Scale fixed point and square source](../../experiments/quantized/stories_ffn_rebalanced_bgv_test.go)

| Source | Gate | Raw square | Relinearized square | Raw fourth power | Relinearized fourth power |
|---|---:|---:|---:|---:|---:|
| Projected gate | 3/3 | 3/3 | 3/3 | 0/3 | 0/3 |
| Fresh clear gate | 3/3 | 3/3 | 3/3 | 3/3 | 3/3 |

The logarithmic centered physical phase differences were 50.49–50.86 bits
at the projected gate, 99.84–100.90 bits after its first raw square and
148.9994–148.9999 bits after its raw fourth power. The corresponding fresh
values were 3.46–3.81, 53.73–53.83 and 103.97–104.36 bits. Both policies use
the same field, scale, active basis and squared clear polynomial. These are
modular differences relative to a separately encoded clear reference. They
locate failure and do not estimate the unwrapped residual after failure.

## Exact two-drop margin

The basis yields `Q=1427247689595779452084311915043193170176901121` and
`QP=1645504553735388759784627603102256580125507318554604806158794753`.
I checked primality by deterministic 64-bit Miller–Rabin and constructed
an element of order 16,384 in each Q, P and plaintext field. The internal
tensor basis uses the first three 61-bit downstream primes at this order.
It is disjoint from the published basis and the three fields. Its product is
strictly greater than `NQ+1`, enough to contain each centered integer quotient
of a degree-two tensor component by Q under the centered-input coefficient
bound. The realized outer product has log₂ about 209.999999997 and passes
the ordinary-LWE screening inequality. The gate diagnostic releases Galois
and relinearization keys at level two for distinct symmetric keys in each lane.
Their joint related-key security and equivalence to the CKKS control remain
open. [Pinned basis choice](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) ·
[LWE screening reference](https://cic.iacr.org/p/1/4/26/pdf)

For a degree-one ciphertext at the full basis, take the centered normalized
phase `r = center_Q(T·phase)` before the first drop. The ordinary rescaler
subtracts each component's centered representative modulo the dropped prime
and divides by that prime. For a drop of `qᵢ`, let `ρᵢ` denote the phase under
the same secret of those two signed remainders. Coefficientwise
`2|ρᵢ|≤(H+1)(qᵢ−1)` for secret coefficient norm `H=||s||₁`, by the negacyclic
convolution bound. Writing `q₂u₁=r−Tρ₂` and `q₁u₀=u₁−Tρ₁`, the congruence in
the dropped prime gives the exact division. When the first quotient does not
wrap, the normalized error contributions telescope because
`q₂(q₁−1)+(q₂−1)=q₁q₂−1`. Thus the strict condition

\[
2\lVert r\rVert_\infty + T(H+1)(q_1q_2-1) < q_0q_1q_2
\]

implies `2|u₁|<q₀q₁` and `2|u₀|<q₀`. Multiplying the two exact quotient
equations gives `q₁q₂u₀ ≡ r (mod T)`. The native metadata divides the scale
by each dropped prime modulo T. With these units and a correct initial
decode, both quotient representatives produce the same exact plaintext.
For `H≤8192` and the largest T, the threshold for `||r||∞/Q` is
`640001500032973234730511380092503539228360705 /`
`2854495379191558904168623830086386340353802242`, or about `0.224208280279`.
The stated `0.22420` condition is sufficient. This is a worst-case sufficient
envelope. The scalar theorem takes the quotient equalities and remainder
bounds as premises. The actual run never reaches the required full-output
state. [Frozen theorem target](../batches/060-rebalanced-bgv-ffn.md) ·
[Pinned component rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go) ·
[Pinned metadata update](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

## Tensor scope and an excluded narrow repair

The retained kernel first computes the centered quotient `round(Cⱼ/Q)` of
each raw tensor component `Cⱼ`, then multiplies by T. For centered physical
component lifts `x,y`, put `F=x+ys`, `r=center_Q(TF)` and
`β=(TF−r)/Q`. Let `ρ` be the quadratic phase of the three signed remainders
`center_Q(Cⱼ)`. In integer negacyclic arithmetic the raw square's normalized
phase is congruent modulo Q to

\[
W=2\beta r + (r^2-T^2\rho)/Q .
\]

The expression is integral because it results from subtracting `Qβ²` from
the full normalized quotient. When the incoming phase decodes exactly,
`W mod T` is the expected square at the new scale. The relation contains
both lifted phase carries and the actual remainder term. Neither carries nor
remainders inherit a fresh-error independence law. Reallocating the prime
widths increased full-basis headroom and also changed the recorded incoming
residuals. The paired reset inside each field isolates the importance of the
input state more directly than the across-batch parameter change.
[Pinned tensoring and quantization](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) ·
[Finite-field BGV/BFV noise mechanisms](https://eprint.iacr.org/2021/204)

Replacing only the fourth tensor's `T·round(Cⱼ/Q)` by
`round(T·Cⱼ/Q)` on the same incoming ciphertext is insufficient. Each
component changes by at most `floor(T/2)`, so the physical quadratic phase
changes by at most `floor(T/2)(1+H+H²)`, below `2^63.15` here. For the
expected canonical coefficient `M∈[0,T−1]` let `d` be the centered physical
difference relative to `T⁻¹M`. With `Q>T>2` its decoder wrap quotient has
magnitude smaller than T, so correct decoding requires `M+Td` to be centered
without a wrap. In particular `|d|<Q/(2T)+1`. At the coefficient attaining
the observed raw fourth-power maximum, all three lanes exceed this necessary
radius plus the rounding-order adjustment bound. Distance on residues modulo
Q gives the same exclusion if that coefficient crosses the centered midpoint
after the change. This comparison fixes the actual fourth-power input.
Changing earlier operations or the representation can change that input.
[Centered decoder theorem](../../Mollu/BGVDecode.lean) ·
[Pinned coefficient decoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

## Wire and decision

Three degree-one lanes at N=8,192 cost 6,144 bytes for each bit summed across
the request and reply primes. The input uses bit lengths `[52,49,49]`.
Strict coefficient packing costs 1,241,088, 1,542,144 and 1,843,200 bytes for
one, two and three output limbs, respectively. Only one output limb fits
the Batch 056 floor of 1,245,184 bytes. The difference is 4,096 bytes or
0.329%, before framing and codec cost. Under this separate-prime wire model,
`2b₀+b₁+b₂≤202` is necessary to tie that floor. A positive instance of the
two-drop worst-case sufficient bound for all dense ternary keys and the
largest T requires `q₀>T·8193(1−1/(q₁q₂))`, which forces `b₀≥52` with these
NTT orders. Then the modeled input width is at most 150 bits. This constraint
combines a particular packing model and sufficient rounding envelope. It
does not bound other encodings or the actual success of a smaller exit prime.
[Passing CKKS raw comparison](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json)

Reject the frozen three-field allocation for the exact release contract. The
initial square and fresh reset are reproducible diagnostic advances. The
measured blocker precedes terminal rounding, and the isolated modification to
the fourth tensor's rounding order cannot rescue those same inputs. A follow-up
must change the incoming error or the tensor calculation itself before the
observed fourth-power boundary. No online speed, deployed wire reduction,
uniform precision or new FHE scheme follows. The prospective success branch
checks shortened slot accuracy against the reference. A future measured
transport claim should also round-trip the actual shortened ciphertexts and
run output reconstruction on what those frames decode to.

```sh
qgo=experiments/quantized
cat "$qgo/stories_ffn_rebalanced_bgv_test.go" \
  "$qgo/stories_ffn_smaller_bgv_test.go" \
  "$qgo/stories_ffn_wide_bgv_square_test.go" \
  "$qgo/stories_ffn_wide_bgv_test.go" \
  "$qgo/stories_ffn_field_jet_test.go" | shasum -a 256
shasum -a 256 .check/b060/quantized-rebalanced.test \
  .check/b057/wide-bgv-fixture.json benchmarks/batch-060-rebalanced-squares-m1max.json
python3 - <<'PY'
import json
import math
from pathlib import Path

raw = json.loads(Path('benchmarks/batch-060-rebalanced-squares-m1max.json').read_bytes())
q0, q1, q2 = raw['q']
q = q0 * q1 * q2
degree = raw['ring_degree']
assert q * math.prod(raw['p']) < 2**214
assert raw['full_application_followup'] is None
assert not raw['admissible_one_limb_release']
for field in raw['fields']:
    t = field['plaintext_prime']
    scale = (-q) % t
    assert field['retained_scale_mod_t'] == scale
    assert (q - t * (degree + 1) * (q1*q2-1)) * 100000 > 2 * q * 22420
    bound = (t // 2) * (1 + degree + degree**2)
    for arm in field['arms']:
        projected = arm['source'] == 'projected-gate'
        for index, stage in enumerate(arm['stages']):
            assert stage['scale_mod_t'] == scale and stage['level'] == 2
            assert stage['degree'] == (2 if index in (1, 3) else 1)
            assert stage['checked_slots'] == degree
            assert stage['mismatches'] == (degree if projected and index >= 3 else 0)
            if projected and index == 3:
                assert int(stage['max_centered_phase_difference']) > q // (2*t) + 1 + bound
    print(t, scale)
PY
```
