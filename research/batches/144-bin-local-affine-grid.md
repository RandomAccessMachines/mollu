# Batch 144 · Two coefficients per fine bin

The recurrent B143 wire is limited by four encrypted right
operands. Freeze the following alternative before the
finite scan. Bisect each B102 nominal bin. For a signed gap
word, let `β=word>>37`, `G=round_even(word/2^31)`, and
`H=G−(64β+32)`. Then `H∈[-32,32]` with the exact nominal
address. Choose the original B102 row at `β//2`, including
negative bins, and translate its cubic to `θ=H/32`. For
its four exact local coefficients `b₀…b₃`, keep the line
`(b₀+b₂/2)+(b₁+3b₃/4)θ`. On `[-1,1]`, these corrections
center the even quadratic remainder and leave the cubic
remainder as one-fourth of the degree-three Chebyshev
polynomial. Both identities concern the original cubic.
The gate still uses the finite model reference.

Round left coefficients to `(12,15)` fractional bits and
right operands to `(13,10)`, nearest-even in every lane. Use
denominator `2^25` including the exact mean and the same
`1/2000` gate as B138. Run one full scan at this split.
Keep the resulting range and exact witnesses. Scoped
accuracy depends on the issuer using the same nominal bin
for the selectors and its local coordinate.

## Full-grid outcome

All 16,777,216 output features pass. Maximum outward error
is `0.0004640449680561321`. The worst witness is pair
`(404,362)`, feature 35, with numerator `-13,101,817` and
exact absolute error `8359490980883/18014398509481984`.
The numerator interval `[-47,887,639,36,777,984]` requires
an odd centered modulus of at least `95,775,279`. The
smallest splitting prime at degree 16,384 is unchanged at
95,813,633. The nominal addresses range from −145 to 146.
The exact scan keeps the B138 checkpoint and binary64
target construction. [Grid receipt](../../benchmarks/batch-144-bin-local-affine-grid.json)

## Native shape to test

Use selector index `I=β+256` with high row `I//16` and low
column `I%16`. At grade `g=2i+k`, use `i` as the high row
and `k` as the coefficient. Repeat the low selector modulo
16 across the 32 high rows, so the two-key BSGS lookup can
use shifts 256 and 1,024 at Q2. The Q1 coefficient fold
extends the 16-position sum by a single `+4096` rotation.
The weighted fold uses the original input once and one
`+128` rotation. The head gather and mask remain B143's.

The planned schedule uses 19 Galois actions and three
ciphertext products. It needs only the Q1 `128` and `4096`
keys, dropping one Q1 key compared with B143. Expected
serialized sizes at the existing native format are
15,206,526 B for the bank, 2,885,270 B for the request and
262,462 B for the reply. With one bank and packet the
modeled total is 18,354,258 B versus B137/B143's measured
23,596,278 B for paired CKKS. Recurrent wire remains 604 B
higher per packet. These counts model shapes, without
charging a change to the wire codec or counting an
unexecuted kernel as a successful encrypted comparison.

The shared header-free word count ties per request.
A modeled common prime-bit codec would instead use
2,723,840 B per affine BGV request and 1,593,344 B per
CKKS request before headers. Across both key banks, the
first request and reply, the corresponding modeled totals
are 17,375,232 and 13,795,328 B. The unequal prime widths
are part of the cost comparison.

Advance the native test on the passing field before a
timed comparison. The smaller line is a finite
representation change. Known word-wise lookup and integer
neural inference are especially relevant predecessors.
[Word-wise tables](https://globals.ieice.org/en_transactions/fundamentals/10.1587/transfun.2023EAP1114/_f) ·
[Integer activations in TFHE](https://eprint.iacr.org/2023/257.pdf#page=5) ·
[Composed BGV control](143-terminal-broadcast-headroom.md)
