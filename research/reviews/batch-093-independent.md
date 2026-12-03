# Batch 093 independent review

## Algebraic scope

For fixed `s`, two masks with the same sketch force identical
outputs from the deterministic correction function. This uses no
linearity of that function. On the wordwise high-bit subgroup the
sketch is a linear map over `F₂`. The probe at monomial `X^j`
selects the coefficient at exponent `−j mod N`, with the sign
required by negacyclic wrap. The joint high-bit kernel is therefore
the common kernel of multiplication by the two reduced masks. The
binary quotient ring is `F₂[X]/((1+X)^N)`. A mask of valuation `v`
annihilates precisely the ideal `(1+X)^(N−v)`. For the actual two
masks the intersection has dimension 64 and gives a rank lower
bound of 8,128 words on the high-bit subgroup alone.
[Frozen model](../batches/093-multi-value-mask-compression.md)

The full word proof is valid. For even power-of-two degree, all
interior binomial coefficients of `(1−X)^N` are even. The two
endpoint terms cancel in the negacyclic quotient. Thus `π^N=2U`
for `π=1−X`, with augmentation `U(1)=−1`. Odd augmentation gives
a unit modulo 2 and lifts to a unit over `Z/2^64` by nilpotence of
the ideal `(2)`. If `D=π^v V+2W` with `v<N` and `V` of odd
augmentation, multiply by `π^(N−v)` to get `2Z` where
`Z=UV+π^(N−v)W` also has odd augmentation. This constructs the
certificate `E=π^(N−v)Z⁻¹` and gives `DE=2`.

If an `R`-linear sketch has fewer than `N` rows, its integer
matrix lift has a nonzero rational null vector. Clearing
denominators and removing its common power of two keeps it in
that exact kernel and leaves an odd coordinate after reduction.
Thus `2a≠0`. The certificate implies `aD≠0`, so some allowed
monomial reads a nonzero correction. Multiply the kernel vector
by a power of two to put that coefficient at exactly the torus
half-turn. The common answer for the scaled mask and zero is then
at circular distance at least `1/4` from one target. The proven
8,192-word lower bound therefore covers exact correction and
strict uniform error less than `1/4` in the declared linear model.
The identity sketch attains 8,192 words.

The distinction from arbitrary bit codecs is substantive. The
certificate forces the full joint kernel into the high-bit subgroup.
Its exact size is therefore `2^64` from the binary calculation.
An exact codec outside the linear model can keep the 63 low bits
of every coefficient and encode the high-bit vector modulo that
joint kernel. This takes `64*8192−64` bits. The quotient size also
makes this the minimum for an arbitrary exact fixed-length binary
codec with the same probes and no side information. The theoretical
maximum saving for such a codec is eight bytes. This is an exact
counting observation and supplies no throughput result or matching
bound for arbitrary approximate codecs.

## Independent finite checks

I rebuilt the 611 affine table rows with Python Decimal at
80-digit precision and nearest-even rounding. The signed table
digest matches Batch 089. I folded each of the 16 addresses of
each cell directly into the degree-8192 ring and applied the full
negacyclic coefficient difference. The resulting two hashes match
the archive. Their `L₁` norms are 65,536 and 32,758 and squared
coefficient `L₂` norms are 29,435,124 and 8,943,662. These are
public coefficient norms. Applying them to any ciphertext noise
requires an explicit error model.
[Batch 089 table](../../benchmarks/batch-089-two-token-lut.json) ·
[Mask and rank receipt](../../benchmarks/batch-093-mvb-mask-rank.json)

The full differences have support at exponents divisible by 16.
The ring decomposes into sixteen coefficient-grade copies of the
degree-512 ring. I formed the columns of multiplication by cyclic
bit rotations in each binary block and used packed XOR Gaussian
elimination. The compact ranks are 508, 506 and 508 for the joint
operator. Multiplying each by 16 yields 8,128, 8,096 and 8,128. For
the separate odd-field model I used direct polynomial division.
Each mask is coprime to `Y^512+1` at the stated prime, yielding
rank 8,192 after embedding. This calculation concerns a different
coefficient field from the torus.

I computed independent torus multipliers by multiplying the compact
`D` by `π^(512−v)`, taking a wordwise half of the even residue and
inverting that odd-augmentation element. Exact Python integer
convolution checked `D*E=2` for both actual compact masks and both
masks at degrees 8 and 32. Each convolution used carry-separated
coefficient blocks prior to negacyclic reduction. The resulting
actual multiplier hashes, encoded as little-endian 64-bit words,
were `bcbb69848f685ff48618a841b0b120dcfef11d553a4616a22fb116e1980ece62`
and `da5b44887823bd1a57468c2ca2813c9576d494f0f0d0c37c5332ebee8957a134`.
The logged multipliers use a different construction. The congruence
is the tested property. The embedding `Y=X^16` preserves it.
In the toy rings, `2^63 X^3` agrees with zero on the two identity
probes and gives a half-turn after action by `X^(N−3)`. The odd-field
analogue has coefficient `−1` after that action.

I ran the exact archive replay on macOS ARM64 with Python 3.12.10
and NumPy 2.3.5. The result rules out the proposed unkeyed linear
word reduction under full monomial probes. Correlated mask
distributions, restricted secret actions, keyed conversion, and
probabilistic accuracy have separate obligations. The evidence here
consists of exact plaintext algebra and finite arithmetic. Encrypted
deployment costs and security estimates require separate evidence.

~~~sh
set -o pipefail
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_mvb_mask_rank \
  --b089 benchmarks/batch-089-two-token-lut.json \
  | diff - benchmarks/batch-093-mvb-mask-rank.json
~~~
