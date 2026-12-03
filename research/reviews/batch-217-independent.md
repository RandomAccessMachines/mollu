# Independent review of Batch 217

I independently enumerated the primes congruent to one modulo 64
through 4,000 and the two prescribed tuple orders. The strict CRT
product threshold is 2,045,912,746. The least-maximal three-field
tuple is `(1153, 1217, 1601)`, product 2,246,524,801. The
largest product among three smaller fields is 1,977,110,209.
The least-maximal four-field tuple is `(193, 257, 449, 577)`,
product 12,850,279,873. These products cover the separate factored
numerators. [Frozen catalog](../../research/batches/217-small-field-occupancy-spec.md)

For one output coefficient, the negacyclic pairing
`j=(k−i) mod N` assigns each error coordinate to a distinct
partner. At positive sign, the same-sign corners attain
`t+|D_j+J_i|` and the opposite-sign corners attain
`−t−|D_j−J_i|` as the upper and lower endpoints. Centering
gives `|D_j±J_i|≤t−1`, which proves the two other corner
values cannot extend those endpoints. Negative negacyclic
sign reverses the interval. Multiplication by `t` converts
phase error to decoder-argument units.

I regenerated the two gain words from the actual F40 inputs
with an independent rational exponential enclosure, lifted
by inverse Vandermonde and checked the signed ambient sums.
At t=1601 the value coefficient norm is 6,573,337. All 2,048
coordinates in each channel have a simultaneous unit-error
corner that wraps. All pass the value-only unit control.
For high feature 0, ambient coefficient 7, the clean argument
is 1,475,669. The negative corner reaches −52,571,832,525
and changes the first field reply from 772 to 1,499 with carry
−1. The opposite corner reaches 52,579,570,853 and changes the
first reply to 45 with carry +1. Both full vectors change all
32 query replies in this feature. These are deterministic
corners, chosen separately from one output to the next.
[Exact receipt](../../benchmarks/batch-217-small-field-occupancy.json)

For centered lifts, put `h=(t−1)/2`. The gain occupies at
most 256 coordinates. Bounded mean and the triangle inequality
give the global argument envelope
`256h²+h+t[Nt+(N+256)h+1]`. Its maximum over the selected
four fields is 8,241,111,905 at t=577, leaving at least
61,940,108 whole final phase coefficient units. The actual
packet admits 64,393,080 at its tightest field and channel.
The same envelope is at most 396,220,422,255 through t=4000,
so every carry has magnitude at most five. For t≥2113 the
attainable radius on both sides is already at least `Nt²`,
larger than the centered half-width of q. A nonzero carry
then changes the coefficient modulo t, and invertible
query evaluation changes at least one residue. Together with
the t=1601 witness this rejects every three-field tuple in
the stated centered catalog.

The t=1601 direction-average bound also rules out a repair
by alternate integer lifts that preserve the decoded input
value coefficients under this exact decoder and error box.
If an output coefficient were correct for all corners, its
phase would always lie in the cyclic interval
`{t⁻¹r+j mod q}` of width at most 54,941,354, since
`center(tφ,q)=r+tj` for consecutively allowed integers j.
Single-error steps from zero force the centered q
representatives of `D_j,J_i` within that width. Every pair
corner then has magnitude at most twice the width plus t,
below q/2. When placing successive corners with all partial
choices valid, each modular step is therefore its integer
difference between two representatives inside the interval.
The two attainable endpoints must fit that same interval,
but their separation is at least
`2(Nt+||D||₁)=65,608,242`. Here the original centered-t
values give the least possible coefficient norm among
decode-preserving lifts. Each error may independently be −1, 0 or +1. The single
and partial error assignments in the argument use the
zero choice, and the two final endpoints use sign corners.
For larger catalog primes the interval can only shrink.
The condition `2·width+t<q/2` holds throughout the catalog
from 1601 to 4,000. At t≥2113, the separation `2Nt` alone
exceeds the interval width, independently of the value norm.
This is an analytic argument for ordinary scale-one centered
decoding. Security and a physical error law remain open.

The four-field profile needs eight ideal QP tensor calls at
degree 16,384, with 131,072 positions per limb over the
packet. B216's four-query profile needs 32 calls at degree
2,048, with half the coefficient volume and two rather than
four field passes. B216 covered value-only unit error, so
that arithmetic comparison leaves the error contracts
distinct. The packed producer, map and return, disclosure
and successor, and their joint key costs remain unpaid.
[Four-query reference](../../research/batches/216-query-crt-head-fold.md) ·
[Paid CKKS reference](../../research/batches/168-shared-weighted.md)

A more closely matched arithmetic control is two 16-query
chunks at degree 8,192 in the three selected fields. These
fields split the 16-query subring. With 128 gain coordinates,
the same universal simultaneous-error bound is 31,735,920,993
at t=1601, leaving 7,648,115 whole phase coefficient units.
This control uses 12 ideal tensors and 98,304 coefficient
positions per limb over the full packet. The four-field
profile has fewer tensor calls, while the three-field control
uses 25% fewer coefficient positions. These are analytic
counts and guarantees in the centered-box model. The smaller
ring, paid gain assembly and ciphertext transport require
separate deployment evidence.

I ran the byte replay and the separate exact check on
CPython 3.12.10 and macOS ARM64 under ordinary CPU leases.

```sh
python3.12 -B -m experiments.small_field_occupancy --verify
```
