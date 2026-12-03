# Batch 150 · Character contraction along head orbits

Freeze at `1ea6ef84411ea3a64bb9dd66d4cd7a3259ad454f`
with the corrected B149 diagnostic in the worktree. The
single dense Q1 layer passed its transported coefficient
checks but lost all final residues on three of eight
packets. Preserve B145's F25 model, packed warmup and
32-query packet, N=16,384, Q/P/t, prepared operand count
and `1/2000` terminal gate. Test whether a head-orbit trace
pairing can replace all Q1 and Q0 masks in this workload.

Use the B149 native temporary lookup and coefficient
fold, with `u` of period 256 in each row. In final
coordinates `p=q+32f+2048h`, set `x(p)` to the slot
evaluation of ring monomial `X`. Let `R_s` denote the
native pull rotation of `s` columns. Put
`Z₀=Σ_{j=0}^3 Xʲ R_(32j)u` and `Z₁=R_128 Z₀`. Set
`x₀(p)=x(p)` and `x₁(p)=x(p+128)` with row wrapping.
For component `j`, `R_(32j)u` reads the first coefficient
of the sheared pair belonging to head `(f+j) mod 4`
in that row. Its coefficient parity is
`⌊((f+j) mod 8)/4⌋`. The opposite channel flips that
parity. Each component is constant around the four-entry
orbit `p+2048h` at fixed row, query and feature.

The issuer encodes each corresponding value weight as
`Ŵ_ν(p)=(1/4)Σ_j x_ν(p)^(-j) W_(ν,j)`, where the
specified `W_(ν,j)` is the B145 integer for the selected
head and parity. Encode them at B149's field scale
`q1 mod t` and add the same scale-one sheared mean after
the value rescale. Along each head orbit, `x_ν` is a
nonzero constant times successive powers of a primitive
fourth root. Summing `Σ_ν Z_νŴ_ν` over the orbit retains
exactly the matching terms. A row exchange sums both
head groups. Intermediate slots carry mixed head values.
The released slots must reproduce the exact B145 all-head
numerators.

Use three public monomial multiplications at Q1. Each
is a signed coefficient permutation in the negacyclic
ring. Encode the actual field roots using Lattigo's
slot evaluation of `X` and independently reconstruct the
evaluation ordering and orbit checks. The 20 Galois
actions, two relinearizations, two rescales, three
encrypted products and key caps are those of B149. The
15,206,398 B key bank and 3,147,732 B request plus reply
are forecasts from the same wire shape. The issuer now
performs additional clear field arithmetic. Charge that
work rather than counting weight preparation as free.

Run four fresh diagnostic key blocks with both the
warmup and occupied packet in each arm, paired by public
input with a B145 head-fast control. Require exact stage
digests and terminal numeric metadata, with the maximum
terminal coefficient residual at most one tenth of the
control maximum to advance toward a wider field. Failed
stages close this tested profile. If accuracy passes,
run six fresh diagnostic blocks encompassing all
permutations of character BGV, B145 affine and
paired-complex CKKS. Match online boundaries and report
issuer, setup, allocations, key and ciphertext wire
independently. The sampled CPU target is a median ratio
at most 1.05 against B145 and at most 0.95 against CKKS,
with the character arm ahead of CKKS in each paired
block. A margin suitable for F25 is not a proof of F29
precision or low tail probability.

This is a trace pairing applied at an internal prepared
cut. The construction changes the issued weight payloads
and leaves encrypted weight production, following model
layers, native codec comparability and related-key
security open.
[B149 one-layer control](149-sheared-affine.md) ·
[B145 native control](145-encrypted-affine-cut.md) ·
[Halevi–Shoup slot trace and automorphisms](https://shoup.net/papers/helib-design.pdf)

## Outcome

All eight diagnostic packets under four character keys
reproduce all twelve exact stage digests. The maximum
final coefficient phase residual is 1,812 versus
4,350,658,434 for the paired control. The improvement
in the maximum observed residual is about 2.4 millionfold.
In the first occupied packet, the temporary coefficient
residual is 15,873,924, and the monomial transport's two
maxima are 15,873,508 and 15,873,497. The Q1 product and
rescale yield residual 120 at Q0. Release reaches 1,389.
This supports the low-noise transport mechanism on the
paired samples. It does not provide an error tail bound.

All twelve character packets, twelve B145 packets, and
twelve paired-complex CKKS packets in the balanced
campaign pass. The largest character model error is
0.0003201811. The six timing blocks are diagnostic and
had no reserved CPU window. macOS indexing activity was
observed before launch. CKKS retains its timed operation
trace. All base Q/P profiles are recorded in the raw files.

| Occupied packet metric | Character BGV | B145 affine | Paired CKKS |
| --- | ---: | ---: | ---: |
| Median online process CPU | 66.194 ms | 61.834 ms | 184.627 ms |
| Median issuer process CPU | 8.307 ms | 8.166 ms | 9.535 ms |
| Median online allocation churn | 17,910,224 B | 14,760,040 B | 102,024,968 B |
| Actual native bank | 15,206,398 B | 15,206,526 B | 20,449,150 B |
| Native request and reply | 3,147,732 B | 3,147,732 B | 3,147,128 B |

The median paired CPU ratios are 1.07936 versus B145
and 0.360697 versus CKKS. The new path loses to B145 in
all six blocks and misses the 1.05 target. It beats CKKS
in all six. Its useful gain is phase margin at unchanged
packet bytes. The additional online cost is recorded.
Consolidating to one encrypted value product is a
separate numerical and implementation question.

Exact trace pairing and dual slot bases precede this
layout. Gentry–Lee use a related coefficient pairing
over a separate cyclotomic variable. The B150 experiment
uses the existing monomial, native head keys, and prepared
weight duals to avoid dense transport in the same BGV
ring. No ring or secret switch is performed. The exposed
native Galois material differs. Equivalent concrete and
joint related-key security remain unresolved.
[Lean proof](../../Mollu/CharacterContraction.lean) ·
[Primary trace precedent](https://eprint.iacr.org/2012/240.pdf#page=9) ·
[Gentry–Lee, §3.3](https://opencryptology.org/2025/1935/versions/20260428T172000Z.pdf) ·
[Pilot raw](../../benchmarks/batch-150-character-affine-pilot-raw.json) ·
[Balanced raw](../../benchmarks/batch-150-character-affine-campaign-raw.json) ·
[Replay](../../benchmarks/batches-148-150-character-layout-replay.json)

## Reproduction

From the repository root, compile a local diagnostic
binary and generate each exact fixture outside the timed
processes. Use a fresh receipt path for each invocation.
B148 and corrected B149 write their failure receipts then
exit nonzero. The pre-correction B149 source is recovered
by the replay. The power-of-two basis is the same as B145.

```sh
out="$PWD/.check/layout-reproduction"
mkdir -p "$out"
python3 -B -m experiments.stories_blocked_affine --native-fixture > "$out/blocked.json"
python3 -B -m experiments.stories_sheared_affine --native-fixture > "$out/sheared.json"
python3 -B -m experiments.stories_character_affine --native-fixture > "$out/character.json"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
go test -c -o "$out/quantized.test"
MOLLU_B148_EXPECTED="$out/blocked.json" MOLLU_B148_RECEIPT="$out/b148.json" \
  "$out/quantized.test" -test.run '^TestBatch148BlockedAffine$' -test.v -test.count=1
MOLLU_B149_MODE=pilot MOLLU_B149_EXPECTED="$out/sheared.json" MOLLU_B149_RECEIPT="$out/b149.json" \
  "$out/quantized.test" -test.run '^TestBatch149ShearedAffine$' -test.v -test.count=1
MOLLU_B150_MODE=pilot MOLLU_B150_EXPECTED="$out/character.json" MOLLU_B150_RECEIPT="$out/b150-pilot.json" \
  "$out/quantized.test" -test.run '^TestBatch150CharacterAffine$' -test.v -test.count=1
MOLLU_B150_MODE=campaign MOLLU_B150_EXPECTED="$out/character.json" MOLLU_B150_RECEIPT="$out/b150-campaign.json" \
  "$out/quantized.test" -test.run '^TestBatch150CharacterAffine$' -test.v -test.count=1
```

From the repository root, replay archived observations with
`python3 -B -m experiments.replay_character_layout`. The
native evidence used Go 1.25.2 and Lattigo v6.2.0 on macOS
27.2.1 arm64. The B132 roster is deterministic and bound
by digest. The keys and encryptions draw fresh entropy.
