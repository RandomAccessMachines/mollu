# Batch 068 independent review

The paired affine columns have complex rank 64 for the frozen
Stories260K weights. I obtained a second nonsingular minor
certificate over a different prime field. The Lean implication
matches the claim for exact complex-linear output recovery.
[Frozen claim](../batches/068-packed-affine-rank.md) ·
[Exact witness](../../benchmarks/batch-068-stories-ffn-affine-rank.json)

## Algebraic scope

Binary32 weights are dyadic rationals. Dividing the gate column
by five and the up column by 64 places both in
Z[1/10, i]. Reduction modulo any odd prime other than five,
with i sent to a square root of minus one, defines a
ring homomorphism on this coefficient ring. Determinants
commute with that reduction. A nonzero residue certifies a
nonzero complex determinant even though no ring map from
all of Q(i) to a field of positive characteristic exists.

The Lean statement factors the required columns through a
linear map from k coordinates. Independence of the target
columns implies independence of the encoded columns in the
domain. Finite rank then gives n ≤ k. The statement allows
arbitrary encoded vectors of the basis probes. Thus it
also applies if preprocessing is nonlinear and the fixed
complex-linear evaluator must still give the required
column on every probe. A restricted learned input domain
with a different probe requirement needs its own argument.
[Lean interface and proof](../../Mollu/AffinePackingRank.lean)

Here k is the dimension of the latent complex coordinate
space of the specified factorization. Relating that dimension
to ciphertext counts or orbit labels requires separate
representation hypotheses. A conjugate-linear term acts on real input
information in another way and is outside the obstruction.
The conclusion is an algebraic necessary dimension. Latency,
approximate inference and final nonlinear output require
separate arguments. Using a linear and conjugate-linear term jointly is standard
real-linear algebra, also called widely linear estimation
in signal processing.
[Primary linear/conjugate-linear comparison](https://doi.org/10.1109/78.403373)

## Independent arithmetic

I decoded the pinned little-endian binary32 weight arrays,
used exact Python integer ratios, and reduced the leading 64
rows and all 64 columns modulo 257. This field admits the
image i = 16. Backward Gaussian elimination uses one row
swap and gives determinant 55. The prime, imaginary-unit
image, elimination direction, and determinant routine are
separate from the published two-reduction witness. The
weight digest binds the arithmetic to the same checkpoint.

~~~sh
python3 - <<'PY'
from hashlib import sha256
from pathlib import Path
from struct import unpack_from

p, imag = 257, 16
assert all(p % d for d in range(2, 17))
assert imag**2 % p == p - 1
raw = Path('.check/b050/stories260k-ffn-weights.f32le').read_bytes()
assert sha256(raw).hexdigest() == 'c266b296ab25327db55c088bc9ce93411e606786c74499e2170cee2e6e70c9aa'
gate = unpack_from('<11008f', raw, 4 * 64)
up = unpack_from('<11008f', raw, 4 * 11072)

def residue(x, divisor):
    num, den = x.as_integer_ratio()
    return (num * pow(den * divisor, -1, p)) % p

a = [[(residue(gate[row * 64 + col], 5) +
       imag * residue(up[row * 64 + col], 64)) % p
      for col in range(64)] for row in range(64)]
det, swaps = 1, 0
for k in reversed(range(64)):
    pivot = next(row for row in reversed(range(k + 1)) if a[row][k])
    if pivot != k:
        a[k], a[pivot] = a[pivot], a[k]
        det, swaps = -det, swaps + 1
    det = det * a[k][k] % p
    inv = pow(a[k][k], -1, p)
    for row in range(k):
        scale = inv * a[row][k] % p
        if scale:
            a[row][:k + 1] = [(x - scale * y) % p
                              for x, y in zip(a[row][:k + 1], a[k][:k + 1])]
assert (det, swaps) == (55, 1)
PY
~~~

The checkpoint-specific certificate and theorem close
removal of the conjugate branch by an exact 32-coordinate
complex-linear factorization of this affine map. Approximate
rotation schedules and a wider compact real-linear construction
remain open.
