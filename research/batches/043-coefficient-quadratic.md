# Batch 043 pack a terminal quadratic model by diagonal exponents

Freeze this experiment on 2026-12-03 KST after the Batch 041
ciphertext-profile failures. Use the identical frozen Batch 040
integer weights, image cube, and full release of ten scores. Use
one image per query. The requester may copy and subtract pixels
before encoding. The encrypted server performs all quadratic and
weighting work. Report the complete input and output costs.
[Frozen classifier](040-centered-integer-classifier.md)

## Construction

Edge 31 has zero quadratic weight in all classes. Order the pixels
as `(32, …, 63, 0, …, 31)`. Encode pixel 32 at the last of 64
indices and the 63 consecutive differences at the other indices.
Writing those coordinates as `z[i]`, and the original ordered
linear weights as `l[i]`, gives the new difference weights
`-sum(l[j] for j > i)` for `i < 63`. The anchor weight is the
sum of all 64 linear weights. The quadratic weight of the anchor
is zero. This invertible integer input transform uses additions
and subtractions and is independent of the nonzero weight values.

For `i` in `[0,64)`, form `a(i)` by interpreting the six binary
digits of `i` as base-three digits. With stride `s`, encode
`F = sum_i z[i] X^(s*a(i))`. For each group of at most `s` local
class indices `c`, prepare two public polynomials

    L = sum_(c,i) l'[c,i] X^(c-s*a(i))
    E = sum_(c,i) e'[c,i] X^(c-2*s*a(i)).

Negative monomials use `X^N = -1` in the negacyclic ring. Evaluate
`E F² + L F + bias` at encrypted degree two and read coefficients
`0, …, s-1` at the recipient. The largest target index difference
is `728*s + s-1`. This is below `N` in each selected geometry.
Equality modulo `N` at a target forces equality of the signed
exponents. Residues modulo `s` then identify the class. For the
quadratic branch `a(i)+a(j)=2*a(k)` requires all three progression
words to coincide because their digits never carry in base three.
The stock reference squares once, then uses five component-by-plaintext
products per output group. The timed schedule instead factors each
group in NTT form. For input components `(c0,c1)`, let `u=E*c0`,
with `E`, `L` and `B` in the actual arithmetic scale. Return
`((u+L)c0+B, (2u+L)c1, (E*c1)c1)`. This costs five ring products
per group and shares the two input Montgomery conversions across
groups. Require coefficient equality with the stock schedule in
both schemes before timing. Both schedules use no evaluation key
or auxiliary primes. Bias centering uses the Batch 040 offsets.

## Frozen arithmetic statements

Let `ternaryWord` read the low `d` binary digits into a natural
number with radix three. The theorem `Mollu.ProgressionPacking.midpoint`
states that if `ternaryWord d i + ternaryWord d j = 2 * ternaryWord d k`,
both words on the left equal the word on the right. It applies to
all natural word indices, including indices with equal low digits.

For integers `n`, `stride`, `cls`, `target`, `offset`, let
`exponent = cls + stride * offset`. The theorem
`Mollu.ProgressionPacking.target_of_residue` assumes `0 < n`,
`0 < stride`, both class indices in `[0,stride)`,
`-n < exponent-target < n`, and `exponent % n = target`.
It concludes `cls = target` and `offset = 0`. The implemented
negacyclic sign and finite model correspondence have their own
executable checks.

## Profiles, controls and measurement

Use `N=8192, s=10` and `N=4096, s=5`. Both exact BGV and CKKS
use this layout, native plaintext products, one ciphertext square
without relinearization, no P basis and the same exact Q prime per
paired profile. Try log-size requests 52, 56 and 60 with one Q,
then a common 44+44 shape as a wider diagnostic control. BGV uses
ordinary tensoring and plaintext modulus 65,537. CKKS can use
coefficient encoding and the largest dyadic input scale `D` with
`2*(maximum_centered_score + 1)*D² < product(Q)`. The quadratic
mask scale is 1, linear mask scale is `D` and centered bias scale
is `D²`. Compare all ten integer scores against the same exact
fixture. BGV requires equality and CKKS requires 0.25 raw-score
units per released coordinate. Record where a low-Q profile fails.

If both coefficient schemes pass, compare them at the lowest
screened common Q for each geometry. Use fresh keys and hold out
eight of the test fixtures from the profile screen. Use four paired
key blocks with order ABBA, one extrema warmup and all eight
held-out timed observations in each arm of each block. Retain the
strong striped SIMD CKKS one-query comparison from Batch 042, whose
parameters, input layout and output format differ. Measure client
encoding and encryption, online evaluation, decryption and target
decoding separately, with total client-plus-server time, allocation,
key bytes and ciphertext bytes reported independently. Serial host
timings without a reserved observer window remain diagnostic. A
win specific to the new layout requires the same output contract
and comparison against coefficient CKKS as well as SIMD CKKS.

One requester supplies its own image and holds the decryption key.
The model weights are public. The decryptor sees the full output
polynomial and may use the ten declared coordinates. Extra
polynomial coefficients are determined by the requester's own
input and public parameters up to noise. A private model, a
different recipient, a decryption oracle, or an additional
encrypted nonlinear layer changes the deployment contract. At
common Q, both coefficient arms publish one ordinary RLWE
ciphertext with the same secret and error distributions. Ordinary
RLWE security is conditional and concrete estimates remain open.
