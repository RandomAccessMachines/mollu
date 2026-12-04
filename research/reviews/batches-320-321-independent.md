# Batches 320–321 independent review

B321 qualifies true `Y=X²` ingress and trusted release for 4,096
logical queries in the existing N8192 BGV ring. The transparent
draw and all four masked draws pass the exact integer contract.
The change keeps the 23,563,360-byte packet, full-degree decryption
and server tensor work. B320 also establishes that the projected
B315 masked archives still fail at the rejected narrower basis.

## Distinct charts and native projection

At B316's order-16384 field root, dense copied rows assign equal
values at exponents `e` and `−e`. This gives inversion invariance.
For B321, the roots of `Y=X²` pair ambient exponents `e` and
`e+8192`. The independent full root enumeration verifies both maps.
Writing `u_A,u_B` for the 2,048-query halves of the compact order,
the ambient rows of B321 encode `[u_A,u_A]` and `[u_B,u_B]`.
I independently reproduced B320's tiny layout witness where
averaging the old dense rows in the even chart returns
`[2,3,4,5,2,3,4,5]` and the true chart returns `[0,1,2,3,4,5,6,7]`.

The native codec checks full ambient splitting before constructing
the smaller message ring at `LogDimensions=(1,11)`. Ingress uses
the small inverse T transform and `NTTSparseAndMontgomery`'s
replication of the short Q transform in ordinary full-degree NTT
arrays. The full-field root 94083 squares modulo T = 147457 to
62093, the recorded order-8192 decoder root. Release decrypts
under the full secret first. `columnRootProjection` matches actual
Q-domain `X²` evaluations against the small `Y` evaluations for
each limb and verifies each contiguous fiber. It averages their
ordinary RNS words modulo each odd prime before the smaller native
decode. This enforces the even-coefficient projection on the phase.
The existing [parity identity](../../Mollu/Parity.lean#L8-L29)
gives that phase in the `(1,X)` algebra. This review checks the
backend operation by source inspection and exact sampled execution.

For a centered phase `A(Y)+XB(Y)`, the even square is `A²+YB²` and
the odd square component is `2AB`. The tiny pure-odd witness `10X`
has zero even input and even square coefficient 100. Centering at
193 gives −93, which differs modulo 97. The full square can thus
carry an even error even when its source was odd. Truncating the
ciphertext or secret before decryption would change this argument.

## Archived failure and new qualification

For B320 I independently reconstructed both full integer squares
and their matching half-ring field views from B315 and B316. All
nonzero wrap quotients in the B315 masked draws are off-coset
modulo T. The retained modulus is coprime to T, so every even
quotient nonzero modulo T survives the even projection. The
projected ideal and actual phases disagree at all 4,096 field slots
on each failing masked draw. All four wider B316 draws have no
wrap of either parity.

| Archived B315 draw | Even off-coset coefficients | Odd off-coset coefficients | Wrong projected slots |
| --- | ---: | ---: | ---: |
| Transparent mixed | 0 | 0 | 0 |
| Masked synthetic | 1,092 | 1,114 | 4,096 |
| Masked mixed 0 | 979 | 966 | 4,096 |
| Masked mixed 1 | 52 | 50 | 4,096 |

For example, the first even coefficient of the B315 synthetic draw
is `−197546041570431630900446062875` before centering and
`21693652122139754171919423206` after it. Its quotient is −1 and
small field slot zero changes from −47,831 to 53,985. This
refutes a decoder-only fix to captured dense phases. A fresh
narrow-basis sparse run would use different plaintexts and masks.

For B321, the four input primes and both dropped primes match
B316. The full ciphertext degree and sampler laws also match.
The contrast and square tags remain 118303 and 13568. I verified
the fixture fingerprints and packet identifiers for the transparent
mixed, B303 synthetic, two B301 mixed, and `mollu/b316/fresh/v1`
draws. The frozen driver checks 4,096 logical positions per draw.
It reports zero hidden, original-score, contrast, square-field,
and recovered-integer violations. I regenerated the public
contrast and square targets and checked all 20,480 positions of
each against independent field reconstruction and packet-output
digests. The full field evaluation of the recorded phases gives
the expected two ambient fiber copies in the B321 chart.

A separate modular negacyclic transform and CRT reconstructs all
40,960 signed ambient square coefficients. The first three Q primes
suffice for the masked draws. Their 128-bit product exceeds the
104-bit absolute bounds for reconstruction. The third limb is
verifier scratch and is absent from the retained square. I also
checked the Q-domain fiber averages and both parity product
relations separately at every verification coordinate. There
are zero wraps on either parity in all five draws. All 4,096 odd
contrast and square coefficients on each masked draw are nonzero
over the integers and divisible by T. Both odd parts are zero on
the transparent draw. The smallest sampled retained radius-to-peak
ratio is 5.489606, from mixed 0's even peak
`489487377327978692920235430155`. B316 used separate keys and masks.
This ratio is sampled evidence only.

## Costs and remaining fair comparisons

B321's actual tight frames contain 20,054,048, 2,560,032 and
949,280 bytes, the same counts as B316. The 64 degree-one input
ciphertexts, ten degree-four Q0 scores, and one degree-eight
two-limb square retain 8,192 physical coefficients per
polynomial. The frame header binds the new layout. P and all
evaluation-key payloads are empty. The modeled tensor limb products
remain 288, 180 and 30. Client conversion in B321 uses degree-4096
transforms instead of degree 8192, plus 2,097,152 replication stores
and 49,152 two-root averages. These are modeled conversion counts
for the transmitted values. Key generation, masking, full-degree
decryption and server operations still use the full ring. No
latency, allocation, or residency advantage has been measured.

The first discriminating CPU comparison is B321 against B316 with
the same 4,096 logical output positions. The dense control can
request a 4,096-value output from its full-degree BGV decoder and
leave redundant-row inspection in an untimed correctness check.
Both paths should charge fresh-client setup, ordinary copies,
packing and opening the three frames, and trusted release of the
same outputs at a common boundary. Keep secret phase and hidden/contrast
diagnostics outside both timers. Split preparation and conversion
costs in the ledger, and report the full transaction as well as the
paired conversion span. Preserve the existing correctness gates,
fresh key units, balanced order and reserved observation binding.

A B319 comparison is a separate cross-scheme experiment under the
same 4,096-query, ten-score and integer-square cut. Its native
33,708,128-byte packet has the same physical ring degree but a
different Q and real-message basis. The ordinary table screen does
not establish matched security. The new result qualifies a BGV
layout for comparison, using existing sparse NTT and root averaging.
It establishes no new cryptographic construction.

## Reproduction

B320 source `08f4c7a31c889ae74c7eef5613d25e0419eb8c14`.
B321 freeze `2ef5994b6ecb2124c5763db0d48bfcaea5278d99` and compiled
source `3142d5a1dc7fb35f7b68d17b483554849e22c9ec`. The native run
used Go 1.25.2 on Darwin arm64, GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=3000MiB. Its uncompressed SHA-256 is
`85f20e49706ab923cc7ea270874e8f519767156aaab1163ffb0ad3dd25e03321`.
Both commands below passed. I checked the B321 replay against
original binary SHA-256
`6f68c7eed508641981fe36b218fb7ae136deef1ac272c87913bb7996ac543d8c`
using `--binary`. The review ran independent arithmetic and archive
checks without generating keys, running native code, or timing.

```sh
python3.12 -B -S -m experiments.stories_b320_bgv_even_chart --verify
python3.12 -B -S -m experiments.replay_b321_bgv_native_sparse --verify
```

[B320 exact receipt](../../benchmarks/batch-320-bgv-even-chart-scout.json) ·
[B321 frozen protocol](../batches/321-bgv-native-sparse-spec.md) ·
[B321 native phase receipt](../../benchmarks/batch-321-bgv-native-sparse-raw.json.gz) ·
[B321 exact replay](../../benchmarks/batch-321-bgv-native-sparse-replay.json) ·
[B316 control](batch-316-independent.md) ·
[B319 CI qualification](batches-317-319-independent.md)
