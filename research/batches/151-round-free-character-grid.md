# Batch 151 · F29 round-free character prescreen

Freeze one profile at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f`
with the B150 character campaign in the worktree. Retain the
public B144 checkpoint, B102 cubic table, B147 nominal bins,
binary64 model reference, and `1/2000` maximum absolute feature
error over all 512² ordered pairs and 64 features. The test
asks if removing one weighted product is compatible with the
existing finite output contract. B150's phase improvement and
its separate runtime decision are starting evidence.

Keep `β = word >> 37`, `H = round_even(word / 2^31) − (64β + 32)`
in `[-32,32]`, and the exact B144 affine coefficients `C₀,C₁`
in `θ = H/32`. Use `A₀ = round_even(2^16 C₀)` and
`A₁ = round_even(2^11 C₁)`. With F13 unaries `U,V`, compute
the per-head integer

```
(U + V) * 2^15 + (U − V) * (A₀ + A₁ * H).
```

The sum over eight heads has denominator `2^29`. Here both
`A₀` and `A₁ H` use scale `2^16`. The value operand is the
exact unary difference `D = U − V`. The original rounding of
the gap and the unaries stays in issuer preparation.

Run this fixed full grid once. Record gate failures, exact
peak and centered extrema, and the first degree-16,384
splitting prime containing the observed numerator interval.
The scan encloses subtraction from the frozen binary64
reference outward and resolves candidates near the gate with
rational arithmetic. A failure closes this fixed profile.
A pass supports a finite plaintext accuracy claim and
permits a separate BGV investigation at the actual new field.

## Prospective one-product schedule

The encrypted high selector at the addressed row carries
one in the even coefficient lane and signed `H` in the odd
lane. The B150 temporary lookup, high-selector product and
coefficient fold produce `u` with `A₀` and `A₁ H` in the two
grade parities for each head and query. Replacing the second
character channel by `c = u + R_128 u` gives the same affine
factor in both parities. Apply a single character sum
`Z = Σ_j Xʲ R_(32j) c` with four head terms. The Q1 operand
contains `(1/4) Σ_j x(p)^(-j) D_(q,η_j,f)` with the same
row and sheared head mapping as B150. The existing head
orbit sum therefore projects out matching head contributions.
The level-zero mean and row-exchange tail remain, with
the F29 integer mean.

The existing three-prime ciphertext chain and one-prime
key-switch basis give a shape forecast of 20 Galois
actions, three monomial multiplications, two encrypted
products, two relinearizations and two rescales. At the
same key caps and serialization, the 15,206,398-byte bank
is unchanged. One Q1 ciphertext of 524,622 B is removed
from the B150 request, giving 2,360,648 B per request plus
262,462 B per reply. The modulus, scales, issued transcript,
phase margin and performance require fresh native evidence.
These costs account for prepared ciphertext shapes. They
leave fresh issuer work and encrypted factor production open.

[B147 F28 decision](147-round-free-affine-ingress.md) ·
[B150 character control](150-character-affine.md) ·
[B150 exact field pairing](150-character-contraction-theorems.md)

## Outcome

One of 16,777,216 outputs fails the fixed F29 contract.
At pair `(428,370)`, feature 20, the numerator is `−225,933,717`
and the exact absolute error is `9928229648675/18014398509481984`.
Its outward enclosure is `0.0005511274574862558`. For these
same rounded unaries and gap, the exact affine line has signed
error `+0.000403218386770543`. F16 constant rounding contributes
`−0.0000015613958339599776` and F11 slope rounding contributes
`+0.00014947046654967266`. Both the B144 F25 arithmetic and
the rejected B147 F28 profile pass at this specific coordinate,
with absolute errors `0.0004338348297940331` and
`0.00045345220850573353` respectively. The outputs illustrate
that finer individual coefficient quantization can worsen a
particular sum when its signed errors combine differently.

The centered interval is `[-766,223,742,588,447,744]`.
This requires `t≥1,532,447,485`. The first splitting prime at
degree 16,384 is `1,532,461,057`, a 31-bit field. The field
would resolve centered capacity for this finite interval.
The accuracy failure closes this profile before native execution.

The full scan ran once on macOS ARM64 with CPython 3.12.0
and NumPy 2.3.5 under the three single-thread settings below.
All integer magnitudes stay below `2^53`. The one-step outward
enclosure covers the difference from the pinned binary64 target.
Near-threshold counts compare exact rational differences. The
lightweight verifier reconstructs the affine table independently
by binomial translation and checks the archived witnesses and
minimum splitting prime.

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' \
  python -B -m experiments.stories_round_free_character_grid \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_round_free_character_grid --verify
```

[Exact grid receipt](../../benchmarks/batch-151-round-free-character-grid.json)

### Follow-up on archived coordinates

An F30 witness-only calculation used F17 constants, F12
slopes and mean multiplier `2^16`. All five distinct archived
peak and extremum coordinates from B144, B147 and B151 pass
this calculation. The former F29 failure has numerator
`−452,052,999` and exact absolute error
`6814965561635/18014398509481984` (`0.0003783065839277344`).
Its fixed-unary exact affine error remains positive at
`0.000403218386770543`. Constant and slope rounding contribute
`−0.0000009904950957206893` and `−0.000023921307747087894`.
The largest replayed F30 error is `0.000447398508357455` at the
B144 peak. This comparison uses archived head inputs and
the exact affine arithmetic above. A new full grid remains open.

The replayed F30 interval is `[-1,532,451,435,1,176,895,488]`.
It requires a splitting prime of at least `3,065,085,953`.
For a global capacity bound on this same finite input domain,
nearest-even gives `|round(2x) − 2 round(x)| ≤ 1` in both
coefficient lanes. With B144's recorded `|D|≤10,611` and
`|H|≤32`, the F30 numerator differs from twice the F29
numerator by at most `8·10,611·33 = 2,801,304`. The F29
extrema therefore give `|numerator_F30|≤1,535,248,788`.
The splitting prime `3,070,722,049` is sufficient for that
enclosure. Both primes are 32-bit. The interval guides a
single prospective F30 prescreen without fixing its exact
minimum modulus or asserting its model accuracy.
