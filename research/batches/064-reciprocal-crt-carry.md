# Batch 064 exact word-sized carry for three-limb base extension

Frozen on 2026-12-03 KST after the Batch 063 midpoint analysis
and before running the native boundary fixture. The pinned
Lattigo carry computed from binary64 fractions can round a
value just below an integer to that integer. Reproduce it on
the public Batch 060 coefficient basis and check a different
implementation. This batch concerns a base-extension kernel.
It leaves the failed FFN closed.
[Batch 060 basis](060-rebalanced-bgv-ffn.md) · [Pinned conversion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go)

For positive distinct source primes `q_i`, with product Q,
use the usual normalized residues `y_i ∈ [0,q_i)`. The exact
integer carry is `floor(sum_i y_i/q_i)`. The new word path
precomputes `R_i=floor(2^128/q_i)` as two machine words and
computes `a_i=floor(y_i R_i/2^64)` without division. This is
`y_i*R_hi + high64(y_i*R_lo)`. For every limb,
`0 ≤ 2^64 y_i/q_i−a_i < 2`. Accumulate the three lower
words exactly, with high word k and low word r. Return k if
`r+6 ≤ 2^64`, since the open upper end excludes the next
integer. Use exact integer CRT for the ambiguous carry.
This fixes the carry on the full canonical domain and leaves
each target reduction independent of the quotient estimator.
Use normalized-residue CRT and a Euclidean bigint reference
as separate implementations. Keep the invariant exact.

The recipe uses a fixed-point interval and exact fallback,
with no redundant modulus or changes to the public basis.
Approximate CRT carry, fixed-point estimation, redundant
limbs and exact conversion are prior art. The specific
word arithmetic and measured cost need comparison before
any novelty or performance claim. The fallback decision
depends on the input residues. This experiment makes no
constant-time claim.
[Shenoy–Kumaresan](https://digitalcommons.uri.edu/ele_facpubs/710/) · [Kawamura family and carry bounds](https://webusers.imj-prg.fr/~jean-claude.bajard/MesPublis/ARITH21.pdf) · [Halevi–Polyakov–Shoup](https://eprint.iacr.org/2018/117)

Freeze the scalar carry statement for Lean. For integer
`scale>0`, `D>0`, `size≥0`, `0≤r`, `r+size≤scale`, if
`A=scale*k+r`, `D*A≤scale*Z` and `scale*Z<D*(A+size)`,
then `Z/D=k` with Euclidean division. Instantiate with the
exact rational sum `Z/D=sum_i y_i/q_i` and the word interval.
The scalar theorem only verifies the final carry decision.

Freeze a companion bound for the component reciprocals before
proving either scalar statement. For positive `scale` and `q`,
with `0≤y<scale`, assume `qR≤scale²<q(R+1)` and
`scale*a≤yR<scale(a+1)`. Then `q*a≤scale*y<q(a+2)`.
This states the directed error bound without floating point.
The finite-word split and limb count are separate implementation
invariants in the Go prototype.

Check the stock centered mod-up on both sides of the
representative midpoint and on the known exact endpoint
`x=floor(Q/2)`, where the shifted canonical representative is
`Q−1`. For every point, the new centered extension must match
the independent exact CRT reference. Include at least 8,192
deterministic pseudorandom points and record fallbacks. The
native fixture is a public synthetic coefficient calculation.
It does not estimate failure probability on live ciphertexts.
Stop on any fixed-point mismatch. No AI-model timing or
security guarantee follows from this correctness pilot.
