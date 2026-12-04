# Batches 310–311 independent review

The frozen retuned CI control failed the live square contract in
B310. B311 rules out retaining its existing extra limb as a repair.
The B301 mixed packet already exceeds the ideal constant-coefficient
capacity before rescale. On the B303 synthetic draw, the retained
square closely follows the decoded contrast squared, yet inherited
contrast error alone causes 547 rounded integers to fail. The same
input's native componentwise rescale introduces a further large
error on all three masked B311 draws.

## B310 realization and refusal

I reviewed freeze `79eb845b163de8c2fd8923dbe9b8cdf6c4e4db35`,
compiled source `d3711011a0758406fa2f4b9889a54781d312a0a7` and the
six-draw native receipt. I independently regenerated the ordered
public panels and evaluated the exact trained scores. Their square
means are `20767615347/4096` and `20763660119/4096`, selecting
center 5,069,736. Exact primality and splitting checks confirmed
the four frozen square candidates are maximal at their respective
widths. Independent binary-scale reconstruction matched every
hexadecimal tag, and direct cosine evaluation in the native slot
order reproduced the 16 public extremal witnesses to small integer
word differences. All four rows passed the finite clear headroom
screen. The frozen first admitted row selected
`2251799813554177`.

The evaluator restores the public contrast-center difference +206
at the live score tag, squares the encrypted contrast at degree
eight, subtracts the square center at the square scale and applies
the final rounded drop. The released square restores the same center.
The original scores use the Q0 projection. Both earlier drops and
the 4,096-slot real layout are unchanged within this profile.
The frame contract binds the model digest, centers, moduli and
scales. The two original fixture sources are held fixed while
fresh private material varies.

All six predecessor gates passed. I independently reconstructed
all 24,576 archived square targets, complex errors and rounded
results. Every square slot fails on every draw, with no nonfinite
output. Draw maxima range from 194,298,236 to 334,354,392.
The observed contrast errors are far smaller. Even applying
`2*max|d|*ε + ε²` to their observed maxima bounds inherited
pointwise square error on B301 and B303 to about 529.033 and
610.629 respectively. That inheritance alone cannot explain the
recorded native post-rescale errors.

Physical frame bytes are 12,910,624 request, 1,484,832 original
reply and 267,296 square reply, totaling 14,662,752 B. The entire
exposed Q basis is approximately 197 bits in CI, versus about
147.456 bits for the B309 BGV profile. Both use zero evaluation-key
bytes. This qualification gives no matched security or timing result.

## B311 attribution and the exact mixed obstruction

I reviewed freeze `beb4d298d9a1621c8d721e547e1605163d47ba0b` and
compiled source `ae2f4ca4ef6da9adeeae8a01ef11a547024bdef3`. Each
comparison takes the same centered encrypted square and branches
before the last-prime rescale. The latter branch copies the first.
The phase-first quotient is computed only in the trusted audit.
There are two independent mixed masked draws, one synthetic masked
draw and one transparent mixed control.

With p the dropped prime and q the retained prime, I independently
recovered each centered pre-drop integer U by two-prime CRT.
Ordinary native rounding uses the phase R of the lifted centered
component remainders. Its output V satisfies
`p*V ≡ U-R (mod q)`. The trusted phase-first alternative uses
`center_p(U)`; constructing `(U-center_p(U))/p` by signed integer
division recovered every recorded coefficient. All 16,384 native
equations and trusted quotient comparisons agree. My independent
degree-8192 cosine/FFT reconstruction of the full CI embedding agrees
with recorded decoded slots to about 1.70e-7. This correspondence
check uses floating point.

| B311 input | Retained square max error | Native rounded max error | Phase-first max error | Wrong retained rounded integers |
|---|---:|---:|---:|---:|
| Transparent mixed | 2,097,151.848 | 2,097,151.848 | 2,097,151.848 | 4,096 |
| Synthetic masked | 215.170 | 199,287,798.152 | 215.170 | 547 |
| Mixed masked 0 | 2,097,359.929 | 194,402,987.427 | 2,097,359.929 | 4,096 |
| Mixed masked 1 | 2,097,220.369 | 206,216,153.765 | 2,097,220.369 | 4,096 |

The synthetic retained square differs from the decoded contrast
squared by at most 9.1e-8. The three mixed traces' retained outputs
differ from that same reference by the common positive
`Q1 / high_scale ≈ 2097151.847528819` shift, with discrepancies
below 9.4e-8 after subtracting it. This is consistent with the mixed
packet's DC wrap. The transparent control has identical native and
phase-first low phases. All three masked draws change all 4,096
low coefficients under native componentwise rounding, and their
maximum native-versus-phase-first decoded differences range from
192,305,835 to 208,313,306. These same-input observations
identify a separate rescale contribution. Their trusted reference
supplies no evaluator-side correction.

The exact centered B301 target mean is `−4753390049/4096`. Under
ideal CI decoding, the mean of a centered Q1 phase is at least
`−floor(Q1/2)/high_scale`, approximately −1,048,575.924.
The rounded Q0 scale has essentially the same capacity. Both
mean inequalities imply that some B301 slot must miss the
strict half-unit gate. The B303 target mean is
`−190178085/4096` and clears this DC test. I reviewed the
[Lean example](../../experiments/ReferenceCISquareHeadroom.lean)
against its frozen ideal-mean premise. Its finite-sum
contradiction formalizes the mixed obstruction with the exact
high tag. It does not verify native FFT, ciphertext arithmetic,
or the synthetic precision result.

The retained B311 square frame measures 502,304 B, adding
235,008 B over B310's square reply. The diagnostic actually
transports both square frames. A deployment of only one arm
would charge its own square frame. Neither branch qualifies
the unchanged CI profile for a timed whole-successor
comparison against B309's fixed-packet integer release.

## Reproduction

```sh
python3.12 -B -S -m experiments.replay_b310_retuned_ci --verify
python3.12 -B -S -m experiments.replay_b311_ci_square_rescale --verify
python3.12 -B - <<'PY'
from fractions import Fraction as F

q0,p = 288230376150876161,2251799813554177
high = F(170141195820005206756547533889279705815,549755813888)
post = F(170141195829908652232957492517785462855,1237940039285380274899124224)
mixed,synthetic = F(-4753390049,4096),F(-190178085,4096)
for capacity in (F(q0*p//2)/high,F(q0//2)/post):
    assert abs(mixed)-F(1,2) > capacity > abs(synthetic)
PY
```

Both archive replays passed, also with the local compiled binaries
supplied. Uncompressed native JSON SHA-256 values are
`fc251b94f0749779b4cb2dde6d384df9323dec82605c7cf72e37ed03b47e1489`
for B310 and
`542702b46141aa1fa920498dfd36bdc8563420e64cd0dfe0f169dc1e1f4dd2ed`
for B311. The encrypted evidence comes from the archived Go 1.25.2,
Darwin arm64 executions.

[B310 native evidence](../../benchmarks/batch-310-retuned-ci-square-raw.json.gz) ·
[B311 native evidence](../../benchmarks/batch-311-ci-square-rescale-raw.json.gz) ·
[Frozen ideal obstruction](../batches/311-ci-square-mean-spec.md)
