# Batch 316 independent review

The wider N8192 BGV basis passed the frozen integer-output gate on all
four masked draws. Independent reconstruction of the modular square
and signed field release agrees at every tested coordinate. The new
bank-free profile costs 23,563,360 packed bytes per complete exchange,
701,440 more than the rejected B315 profile.

## Profile and phase checks

I reviewed freeze `b448c84b8c5d8f0f1b7761e53ec02b34623ca0c7` and
execution source `81231e49275939071ea69c722acbc89c0ec3e3c1`.
The only Q change is the keep limb, from 194723964682241 to
4773235761119233. The original 33538049 and 33292289 drops keep
the contrast and square tags at 118303 and 13568 modulo T = 147457.
The N8192 standard ring and fully split field both have native root
order 16384. I checked primality, splitting, and the order of the
decoder's recorded root 94083. The score reply keeps Q0 and degree
four. The ordinary degree-eight square reply keeps Q0 and the new
limb. There are no evaluation keys or P primes.

The source generates a fresh symmetric secret for each draw, rejects
a repeated secret identity, and makes one masked ciphertext for each
of the 64 input columns. The four draws are the B303 synthetic panel,
two copies of the B301 mixed panel under separate keys, and the public
`mollu/b316/fresh/v1` panel. I rebuilt the input fingerprints and
checked each of the 4,096 fresh vectors differs from the others and
from both preceding panels. The same ordered queries occupy both
physical root rows. Each draw checks all 8,192 slots. The archived
hidden-value and ten original-score gates also record zero error.

I used a modular negacyclic transform and CRT separately from the
archive replay's integer product. Write `u` for the centered
contrast T-phase. The absolute bound `8192 * max(abs(u))²` is at
most 104 bits on each draw. The two retained primes and one test-only
dropped prime give a 128-bit product greater than twice this bound.
Centering the CRT result therefore reconstructs the integer
negacyclic square. The exact unreduced coefficients match the posted
square phase on all 32,768 coordinates. Direct signed schoolbook
sums agree on selected coordinates, including coefficient 7058 of
mixed 1 at `−890844296573016321246508415100`. I evaluated both
phases independently at the field roots, reversed the tags, and
checked the centered margins, field-square digests, and canonical
integer-square digests against independently reconstructed public
targets. All 32,768 margin and square slots agree.

| Draw | Peak absolute unreduced square coefficient | Centered radius / peak |
| --- | ---: | ---: |
| B303 synthetic | 498260716241315442678603971433 | 5.393 |
| B301 mixed 0 | 192618522639748566957373223300 | 13.950 |
| B301 mixed 1 | 890844296573016321246508415100 | 3.016 |
| B316 fresh synthetic | 397406972548047505485547837842 | 6.762 |

The radius is `2687092849351912988997507096576`. Every wrap quotient
is zero. The new radius was chosen to cover eight times the peak
recorded with B315's old basis. B316's sampled minimum radius-to-peak
ratio is about 3.016. This qualifies the four sampled draws and
leaves uniform phase and accuracy bounds open.

## Packet and exposure scope

The request has 128 full-Q polynomials, the original-score frame has
50 Q0 polynomials, and the square has nine two-limb polynomials. With
widths 50+53+25+25, 8192 coefficients per polynomial and 32 bytes per
frame, their actual tight frame lengths are 20,054,048, 2,560,032,
and 949,280 bytes. Widening the keep limb adds
`(128 + 9) * 8192 * 5 / 8 = 701440` bytes. I checked the distinct
recorded frame hashes and lengths across the four draws. These bytes
exclude network overhead, and the receipt contains no latency or
residency measurement.

The exact full Q product is
`6000592291478864828896609239679922913687109633`, about 152.071869
bits. It fits the ordinary 214-bit N8192 table screen used by B314.
B314's unchanged-prime standard N8192 geometry and projected packet
match B315. Its optional `X²` subring embedding is a modeled packing
choice. The native runs duplicate the two inverse-root rows. For the
restricted B314 transcript I replayed its B313 binding and separately
checked the two known-message constant-coefficient projections
on the signed fixture, obtaining −5 for standard and +9 for CI.
The 64 independent ring masks yield 64 projected equations under
that condition. Expanding to all 262,144 coefficient equations
at N4096 preserves correlations within each mask. The same counting
principle applies to B316 and its larger N. The two packed copies
supply 4,096 independent queries and no extra encryption samples.
The finite table screen leaves ordinary attack costs, ring-aware
analysis and security matching with a larger-ring CI control open.

## Reproduction

The uncompressed native receipt hash is
`d4faecd95d5fcf84bf6e313e720681cfd2205e0d0860b798f361b83b29ff5989`.
The archived native run used Go 1.25.2 on Darwin arm64,
GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=3000MiB. I checked the existing
binary against the receipt SHA-256
`9d9997e420309d8aff39884cd444bfb982ce5ef84374aacbc3f1512adbc83bb5`.
Both commands passed. The B316 verification also passed with that
binary supplied through `--binary`. No new native or timing run was
made for this review.

```sh
python3.12 -B -S -m experiments.replay_b316_bgv_sized_keep --verify
python3.12 -B -S -m experiments.stories_b314_security_fairness --verify
```

[B316 freeze](../batches/316-bgv-sized-keep-spec.md) ·
[B316 native receipt](../../benchmarks/batch-316-bgv-sized-keep-raw.json.gz) ·
[B316 exact replay](../../benchmarks/batch-316-bgv-sized-keep-replay.json) ·
[B315 independent failure](batch-315-independent.md) ·
[B314 exact screen](../batches/314-security-fairness-scout.md)
