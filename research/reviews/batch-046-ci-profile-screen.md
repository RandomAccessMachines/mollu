# Batch 046 real CKKS precision screen

The first low-depth CKKS profiles passed the selected hidden coordinates
in the independent probe and missed the final raw-logit error gate. A
larger retained modulus and a different scale allocation produced passing
stock profiles at the same ring degree. Base-`2^32` decomposition on the
first layer's rotation keys gave a wider sampled precision margin and
increased the serialized bank. The paired experiment must charge that
bank and the extra gadget work if it uses the split profile.
[Graph and gates](../batches/046-encrypted-two-stage-protocol.md) ·
[Backend and profile declarations](../../experiments/quantized/two_stage_ckks_test.go)

## Precision and cost mechanism

The independent probe executed both weighted squares with the real
conjugate-invariant ring at degree 8192, one feature set and stock
Lattigo v6.2.0 evaluation. Use input scale `D`, first and second mask
scales `W1` and `W2`, and Q primes in the order `q0,q1,q2`. At the
hidden rotations the scale is `H = D² W1 / q2`. After the second
rescale the logit scale is `H² W2 / q1`. Adequate headroom is needed
both before and after the drops. A hidden error `e` contributes
`(2 a h + b)e + a e²` to a second-stage term `a h² + b h`, in
addition to fresh second-stage errors. The exact model's hidden
radius is 135. A small raw hidden error can therefore still produce
an unacceptable final score.

The first reduction requires six rotation keys at Q level 1. The
second needs four at Q level 0 after the second rescale. The two
squares share one full-prefix relinearization key. The split variant
changes only the six first-reduction keys. Each active 56-bit Q
residue has two base-`2^32` digits. This trades more key rows and
gadget work for smaller switched digits at the stage whose errors
enter the second square. It also permits public scales different from
the stock schedules. The observations compare complete profiles,
with a same-basis check below to separate the two changes. This is
stock Lattigo key decomposition.
[Trained model fixture](../../benchmarks/batch-046-learned-two-stage-model.json)

## Independent exploratory observations

The local probe ran on an M1 Max with Go 1.25.2, Darwin ARM64 and
`GOMAXPROCS=1`. It used a fresh secret and evaluation-key bank per
profile and fresh symmetric encryption per query batch. The model
artifact SHA-256 was
`ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab`.
At width one it used the first 24 held-out cases and all 20 hidden
extrema. It checked the ten selected hidden coordinates and ten
final logits per query. The width-eight smoke probe used four batches
covering held-out indices 32–63, which overlap the paired run's
width-eight fixtures. Those observations are exploratory. The
integrated gate checks all live copies of the hidden coordinates
and the padding, as well as the rounded release.

The initial `212-deferred`, `212-final-rescale` and
`199-final-rescale` profiles reached maximum selected hidden errors
of 0.01969, 0.02151 and 0.02573. Their final errors were 9.4164,
17.4091 and 19.0263, respectively, against the 0.25 gate. The
subsequent stock sweep gave the following final errors. Q/P and the
three scale columns in the profile identify requested logarithms.

| Q / P | `log2 D,W1,W2` | Width 1 | Width 8 |
|---|---|---:|---:|
| 56,56,44 / 57 | 28,23,24 | 0.263398 | 0.068177 |
| 56,56,44 / 56 | 28,24,22 | 0.147140 | 0.037812 |
| 57,57,42 / 56 | 28,23,22 | 0.291579 | 0.067854 |
| 57,57,43 / 56 | 28,24,22 | 0.289031 | 0.047488 |
| 58,58,41 / 56 | 28,23,22 | 0.163299 | 0.056040 |
| 58,57,43 / 56 | 28,24,23 | 0.130006 | 0.048788 |
| 56,56,45 / 57 | 28,24,24 | 0.389567 | 0.030250 |
| 58,58,42 / 56 | 28,24,22 | 0.165969 | 0.044251 |
| 58,58,45 / 53 | 29,23,25 | 0.210106 | 0.084258 |

The `56,56,45 / 57` profile crossed the gate between independent
draws, with 0.143411 in the earlier passing draw. The exact products for that
profile and `58,58,45 / 53` exceed `2^214` despite their rounded
names. The realized prime product determines admission to the local
modulus-category screen. That screen leaves concrete CI security,
evaluation-key exposure and circular or KDM security open.

The split-key follow-up used one independent 44-case width-one block
for each profile. The stock `56,56,44 / 56` check used the same
scales and a separately generated evaluation-key bank.

| Profile | Base-two bits on first rotations | Max hidden error | Max final error | Serialized bank, bytes |
|---|---:|---:|---:|---:|
| `ci-ckks-212-balanced-phase` | 0 | 0.000276503 | 0.152833 | 7,342,262 |
| Same basis and scales as preceding row | 32 | 0.000300993 | 0.164415 | 12,061,910 |
| `ci-ckks-206-split-rotation` | 32 | 0.000061233 | 0.070122 | 12,061,910 |
| `ci-ckks-213-split-rotation` | 32 | 0.000057332 | 0.057792 | 12,061,910 |

The `206` split profile realizes
`Q=[72057594038321153,72057594037370881,4503599627763713]` and
`P=[4398046150657]` with `log2(QP) ≈ 205.999999882`.
The `213` split profile realizes the same first two Q primes,
`q2=9007199253921793` and `P=[281474976546817]` with
`log2(QP) ≈ 212.999999999`. The serialized bank grew by 4,719,648
bytes compared with the stock capped bank. The same-basis observations
vary both digit size and the realized key draw. The lower errors in the
last two rows support a combined profile as a
fallback if the smaller stock bank misses the encrypted correctness gate.
Uniform precision bounds and the runtime comparison remain open.

Reprobe the retained profiles from `experiments/quantized` using the
integrated screen and a fresh output path. Fresh keys change measured
errors, and the receipt includes exact Q/P primes and failures.

```sh
GOMAXPROCS=1 MOLLU_TWO_STAGE_046_SCREEN=/tmp/mollu-046-ci-screen.json \
MOLLU_TWO_STAGE_046_ONLY=ci-ckks-212-balanced-phase,ci-ckks-213-wide-hidden,ci-ckks-214-balanced-headroom,ci-ckks-206-split-rotation,ci-ckks-213-split-rotation \
go test -mod=readonly -p=1 -count=1 -run '^TestBatch046TwoStageScreen$' -v
```
