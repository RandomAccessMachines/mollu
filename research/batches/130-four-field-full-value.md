# Batch 130 · Full projected value with four residue fields

Frozen 2026-12-03 KST from `44a6a1b`, before new encrypted
sampling. Does the B129 public shift-27 construction return
the complete 64-feature projected value from the actual
encrypted lookup? Use the distinct fields `(193,337)` and
`(241,257)`, with carrier products 65,041 and 61,937 and common
CRT product 4,028,444,417. Round each integer right weight
from B129 using nearest integer ties to even. Divide the
mean exactly by `2^27`. Interpret the centered CRT outputs
at denominator `2^30`.

Compare separate `11×3` and paired `9×5` with the same
source and independent target secret, issued short inputs,
realized ring-up key, field-specific RGSWs, and encrypted
means. Use source degree 2,048 and target degree 8,192 with
the inherited `(Q,P)` basis. Group the 64 outputs as 16
consecutive stride-four blocks. For each head and coefficient
tile, compute and raise the left lookup once per carrier,
and reuse it across all 16 output blocks. For each mode the
full fold uses 1,024 native external products. The expected
prepared communication is 545,516,928 bytes per query, with
64 output ciphertexts. Check actual serialized byte counts.

Use the B128 four measured pairs `(259,421)`, `(423,111)`,
`(416,457)`, `(346,62)` and disjoint warmup `(490,505)` each
at two independently generated secret/key blocks. Alternate
which mode runs first within each block, with reverse order
for the same input across blocks. Freeze `GOMAXPROCS=2`,
`GOGC=100`, and `GOMEMLIMIT=2000MiB`. Ordinary CPU process
measurements are diagnostic. Report preparation, online time,
allocation and serialized input, output and deployed keys.
Charging the input issuer spans its encryption workload.
Report serialization volume regardless of whether timing
records byte hashing, encoding, or actual I/O separately.

Require every selected lookup word, weighted-head feature,
and final decoded residue to match its exact reference at
the actual switched address. Check `±10` admission, phase
sum closure, and every final reconstructed coefficient
against the archived clear target at `1/2000`. Retain all
rejected packets. The prepared issuer and independent target
secret remain part of this interface. Compare the complete
cost to B110 only with its packing, boundary, input and
security differences visible. A complete residue gate alone
does not qualify a workload win.

[Width gate](129-rounded-value-weights.md) · [Prepared control](128-deep-bundled-value.md) · [Packed CKKS](110-packed-attention-control.md)

## Outcome

The separate profile passes all eight packets. It returns
2,048/2,048 field residues and 512/512 centered integer
features. Its largest sampled real error is `3.267283e-4`.
The bundle returns 2,047/2,048 final residues. Its only
miss is draw zero, pair `(423,111)`, feature 21 in field
337. All eight weighted head words and the mean word for
this output are correct. Their signed errors add to
0.509924870545 decoding cells, above the half-cell
boundary. Field 337 reads 150 instead of 149, changing the
centered CRT numerator from −121,570,579 to 691,290,609.
The 812,861,188-unit change is the centered field-337 CRT
idempotent. The packet's maximum real error is 0.757149.

The diagnostic CPU medians are 2.55536 s separate and
2.14533 s bundled. The paired median ratio is 0.839289,
with range 0.834785–0.845647. The bundle fails the frozen
gate. Preparation has median 1.03824 s CPU across the
paired packets. Actual prepared and output wire volume is
545,516,928 and 8,408,960 bytes per query. The deployed
serialized key sets use 124,125,320 and 206,700,680 bytes.

The first driver launch stopped before recording a packet
because its signed-word guard excluded a valid archived
gap of 9,228. The repaired guard accepts `|G|<2^14`
and bounds both unary words by `2^20`. The cubed-gap
weights fit signed 64-bit arithmetic. The numerical
profile, public fixture and replay gate stayed fixed.
[Raw](../../benchmarks/batch-130-quantized-full-value-raw.json) · [Exact replay](../../benchmarks/batch-130-quantized-full-value-replay.json)
