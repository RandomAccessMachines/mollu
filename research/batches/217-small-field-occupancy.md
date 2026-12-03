# Batch 217 · Four small fields restore full-packet arithmetic

Four small fields recover all 32 queries in the coefficient fold
at the original single ciphertext prime. They satisfy a stronger
simultaneous unit-error box than the two-field layout used in B216.
Every three-field tuple in the frozen prime catalog is excluded.
The win concerns arithmetic feasibility. Encrypted gain lookup,
field count costs and the protected successor still determine
whether this representation can compete with CKKS.
[Frozen screen](217-small-field-occupancy-spec.md) ·
[Exact receipt](../../benchmarks/batch-217-small-field-occupancy.json)

## Full-packet matched arithmetic

Keep degree 16,384, the same F13 differences, high/fine codes and
mean, and `Q0=87,961,108,481`. A prime need only split the 32-query
subring, so `t≡1 mod 64` suffices. The ideal plaintext CRT still
covers both signed factored numerators when its product exceeds
2,045,912,746. All tested profiles recover the same clean query
residues. Smaller fields reduce the absolute centered lift of each
coefficient before the ring multiplication.
[B216 embedding](216-query-crt-head-fold.md) · [Guarded capacity](204-aligned-odd-carrier.md)

| Fields | CRT product | Full packet QP tensors | Joint coefficient unit box |
| --- | ---: | ---: | --- |
| 40,961 and 50,177 | 2,055,300,097 | 4 | Fails the value-only box as well |
| 1,153, 1,217 and 1,601 | 2,246,524,801 | 6 | Fails at 1,601 |
| 193, 257, 449 and 577 | 12,850,279,873 | 8 | Passes in all eight field/channel combinations |

The box permits independent unit gain and value errors at **every**
physical coefficient, and unit mean error in the high channel.
Final lowering and relin error are initially zero. The arguments
of the attained interval endpoints can be summed coefficientwise
because the associated value index is a bijective permutation.
For field 1,601 at high-channel feature zero, a full error vector
moves the selected coefficient seven from 1,475,669 to
−52,571,832,525. The carry is −1 and the first actual query residue
changes from 772 to 1,499. An independently reconstructed opposite
corner produces carry +1 and changes the same residue to 45.
The 1,601 field fails at all 2,048 selected positions in each
channel when each position is tested with its allowed extremum.
The individual worst corners may correspond to distinct vectors.

## Why three fields cannot pass this catalog

The three largest eligible primes below 1,601 have product
1,977,110,209, below the required CRT capacity. A tuple with maximum
1,601 inherits the same failing field. Any larger maximum is at
least 2,113. At every selected coefficient one of the attainable
arguments then has magnitude at least `N t²`, which exceeds the
centered Q0 half-width. The centered-lift magnitude across this
catalog is at most 396,220,422,255, so all carries have magnitude
at most five. A nonzero carry survives reduction modulo those
fields. Evaluation at distinct query roots is injective, so at
least one query residue changes.

There is a separate no-wrap obstruction under arbitrary integer
lifts of the fixed encoded values at 1,601. Sum the two directional
endpoint contributions for every pair. Since
`|D_j+J_i|+|D_j−J_i|≥2|D_j|`, their average gives a required
half-width of at least `t(Nt+‖D‖₁)`. Centered lifting minimizes
`‖D‖₁` among the same residue coefficients, 6,573,337 here.
The mandatory half-width is already 52,519,397,721, beyond
43,980,554,240. This argument concerns no-wrap admission.

The obstruction also applies to correct decoding with arbitrary
phase representatives that preserve the encoded value coefficients.
Fix one selected coefficient and its required residue `r`. If
every possible field output is correct, an inverse Vandermonde map
requires this coefficient to decode to `r` on every allowed choice
of errors. The good phases `phi` are characterized by
`center(t phi,q)=r+t m`, with integer `m` in a consecutive
interval. As a subset modulo q they form the cyclic interval
`t^-1 r + m`, of width at most `floor((q−1)/t)`.

Set the mean error to zero. A single nonzero gain error changes
the phase by the signed `D_j`; a single value error changes it
by the signed `J_i`. Both phase endpoints must lie in the good
interval, so the centered q representatives of both words have
magnitude at most its width. Changing one error pair from
`(0,0)` to any corner changes the phase by at most twice that
width plus `t`, below q/2 for all remaining catalog primes.
The difference agrees as an integer with the change of
representatives in the good interval. A walk adding one pair at
a time therefore realizes the full signed sum in that same
interval. The two corner walks differ by at least
`2(Nt+‖D‖₁)`, since decode-preserving value coefficients have
the stated centered-t L1 lower bound. At 1,601 the required
diameter is 65,608,242 phase units, while the good interval
width is at most 54,941,354. For the larger primes, the
`2Nt` term already exceeds the interval width. This proves
the restricted impossibility for the canonical coefficient
decoder and stated simultaneous box. The step uses all
independently allowed minus-one, zero and plus-one choices.

## Four-field precision and price

At 577, the largest actual absolute box argument is
6,825,746,922. The conservative formula with `h=(t−1)/2` and
gain support at most 256 gives a decoder magnitude bound
`256 h² + h + t (N t + (N+256) h + 1)`. It is at most
8,241,111,905 for all four fields. The remaining phase allowance
for one additive residual after the tensor is at least 61,940,108
integer coefficient units using that envelope. The bound concerns
the declared input errors. It gives no failure probability for
joint encrypted lookup, arbitrary-size Gaussian errors or the
unimplemented adapters.

Eight wide tensors spend 131,072 coefficient positions per limb
across the full packet, versus 65,536 for B216’s exact four-query
two-field option at smaller logical degree. Doubling the number
of fields from the original full-packet control also doubles the
number of field passes in a straightforward lookup. Common key
storage is only possible with compatible targets, bases and
payloads. This comparison has two different occupancy envelopes
and no measured runtime ranking. The paid CKKS baseline remains
B168. A useful nearby control keeps the three fields but splits
the 32 queries into two 16-query panels. At actual degree 8,192,
the same universal formula with gain support at most 128 yields
31,735,920,993 at the largest prime and admits the simultaneous
unit box. The 12 ideal tensors use 98,304 coefficient positions
per limb. This option uses more calls and fewer positions than
the full-packet four-field option. Its different physical ring
changes the security and native execution questions. The bound
applies to that physical degree.

The next gate is to assemble gains from the actual encrypted gap
and feed the weighted receiver and the next encrypted consumer.
Compare the four-field full packet with the 16-query three-field
control, and charge the actual field operations, key traffic and
conversions before drawing a conclusion against B168.
[Paid CKKS baseline](168-shared-weighted.md) ·
[Independent review](../reviews/batch-217-independent.md)

```sh
python3.12 -B -m experiments.small_field_occupancy --verify
```

The archive replay uses exact integer arithmetic, CPython 3.12.10
and a CPU allocator slot on macOS ARM64. This batch issues no
native ciphertext or timing sample.
