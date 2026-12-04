# Batches 308–309 independent review

The retained-BGV profile passes the complete fixed-packet successor
contract on all four observed draws. Its degree-eight live square
has the correct field semantics and the trusted canonical decoder
returns all intended integer squares. The original ten scores also
decode exactly after same-tag Q0 projection. This qualification buys
headroom with a wider initial Q chain. It leaves latency, uniform
precision and security unresolved.

## B308 exact scout

I reviewed exact scout `7d06d829d35127469597fbfa27b0f8b846920fea`
and reproduced its committed receipt. I independently squared the
four prior B307 contrast-phase arrays by signed schoolbook convolution.
The maximum unreduced coefficient is
`13702480827006995942601357014`. The factor-eight rule starts
its keep-prime search at 194723964273271, with first aligned
candidate 194723964289025. All 24 aligned candidates before the
chosen 194723964682241 fail base-2 Fermat. The chosen value is
prime by a full-order witness 13 using
`keep−1 = 2^15 * 5 * 7 * 169785823`. Exact retained product is
219239693692571385072365486081 and centered radius is
109619846846285692536182743040. The capacity rule prices the
old sampled phases. B309's new masks require their own checks.

The three smallest distinct eligible 16384-splitting primes excluding
T and the existing basis are 65537, 114689 and 163841. Their widths
are 17, 17 and 18 bits. Keeping the original 50-bit Q0 leaves no
such four-limb chain within the old 100-bit coefficient budget.
The minimum-wire row fails the transparent square. Keeping the
two original divisors and the small keep prime passes the transparent
square but fails the literal replay of each prior masked product.

The inexpensive retain-after-rounding shortcut loses a phase carry.
In the scout's scalar witness, the T-scaled phase prior to reduction is
70, whose representative modulo 65 is 5. Division by 5 of the
component integers gives T-scaled phase 14. The ordinary dropped
phase is 1, and `14−1=13` is the retained modulus times the hidden
wrap count. These are different residues modulo T=7.

The shaped same-Q coarse and fine rounding tests preserve the
input's centered phase U yet fail both square decoders. I checked
the dependence of the proposed phase equation on the unreduced
secret-power carry K. Squaring `U+QK` and dividing produces the
common term `2UK` after removing `QK²`. The coarse and fine
component corrections subtract `T²R/Q` and `TR′/Q`
respectively. The resulting signal is normalized with the
`−Q` inverse tag, and a subsequent Q wrap can change its
field residue. This falsifies a same-Q shortcut justified
solely by a small U on these synthetic degree-four shaped
encodings. It supplies no failure-rate estimate for actual
evaluated ciphertexts or verdict on stock degree-one BFV.

## B309 native output and pricing

I audited source `6da556d688994e7309ad1fbebf4fce0c7e7d69d3`
and the four-draw receipt. The degree-one input uses level three,
and the two original divisors 33292289 and 33538049 are removed
in that order. The hidden output is degree two at level two
with tag 17931. The original live scores and contrast are
degree four at level one with tag 118303. The square is degree
eight at the same level with tag 13568. Both limbs use the
same T-scaled restoring constant +32319 and its corresponding
per-limb inverse-tensor body residue. Ciphertexts use ordinary
batched NTT words with the declared order and no Montgomery flag.

The Q0 delivery is a copy and projection of the wide score,
with the same original tag and legacy reply descriptor. The
native trace checks 204,800 equal, nonaliasing Q0 coefficient words
per draw and exact original scores at both levels. The old
three-limb same-realization reference is an algebraic comparison
based on each ordinary drop's kept-coordinate formula, plus
transparent artifact agreement. This native run tests the
projection within its four-limb ciphertexts. The ordinary
keep-prime drop is a separate B308 modeled arm. B309 executes
no such extra drop.

I independently reconstructed all four integer products with
schoolbook convolution, checked selected coefficients by separate
per-limb convolution and two-prime Garner reconstruction, and
decoded both phase arrays with a recursive F_T transform in the
native 62093 root and paired powers-of-five order. Every raw
square coefficient matches its exact signed integer product.
All 16,384 quotient entries are zero, and the exact field and
canonical-root outputs match all expected slots and digests.

| Draw | Exact square phase peak | Centered radius / peak |
|---:|---:|---:|
| 0 | 6420673627695932378483988916 | 17.073 |
| 1 | 11786363485978392144632817554 | 9.301 |
| 2 | 5504486380393258973808932485 | 19.915 |
| 3 | 12611067043680021390824018318 | 8.692 |

All four client distinctness checks and all three packet-roundtrip
gates passed. I independently counted active widths as
50+48+25+25 and used 32 header bytes per frame. The 64 degree-one
requests use 9,699,360 B. The ten degree-four Q0 replies use
1,280,032 B. The degree-eight two-limb square reply uses
451,616 B. The sum when shipping all three frames is 11,431,008 B.
A live internal square retains nine two-limb polynomials
(589,824 uint64 coefficient bytes), before descriptors and scratch.
These are frame sizes and storage geometry. The correctness run
measures no peak live memory or eligible latency. The modeled
wide graph has 288, 180 and 30 symmetric polynomial–limb
products across its two layers and square respectively.

The exposed Q product grows from
1257133020823559753646275788801 to
244793925947725789080552505319946367591383041, approximately
99.988 to 147.456 bits. The ring dimension, ternary P=2/3 sampler,
bounded Gaussian sampler and empty evaluation-key bank stay fixed.
Concrete assessment of that larger exposure remains open. The
qualified field square can feed a field-semantic consumer. It
matches a CI real square at trusted integer release only when
both satisfy that output contract. This establishes a sampled
widened provisioning result, without a matched-performance or
new-construction claim.

## Reproduction

```sh
prior=benchmarks/batch-307-masked-score-square-raw.json
python3.12 -B -S -m experiments.stories_b308_retained_contrast --b307 "$prior" --verify
python3.12 -B -S -m experiments.replay_b309_retained_bgv --verify
```

Both commands reproduced the archived outcomes. The B309 replay
also passed with its recorded local binary explicitly supplied.
B309 raw SHA-256 is
`54f18d1d1deb927eb7d37bfd38fb876ac7e045ba673ab4a79b20e7b18019d50f`.
The native receipt records Go 1.25.2 on Darwin arm64. I reviewed
the arithmetic and ran the archived checks and independent exact
replays without collecting fresh keys or timings.

[B308 scout](../batches/308-retained-contrast-scout.md) ·
[B309 spec](../batches/309-retained-bgv-square-spec.md) ·
[B309 native receipt](../../benchmarks/batch-309-retained-bgv-square-raw.json)
