# Batches 139–143 · A sampled faster BGV terminal cut

The guarded bin-local BGV program evaluates the complete
32-query terminal projection in **64.884 ms median online
CPU**. The fresh paired-complex CKKS control takes
185.642 ms. The median of paired ratios is 0.349071.
All four pairs favor BGV. All 24 BGV packets under 12
independent keys and all eight CKKS packets pass their
exact or numerical gates. This is diagnostic performance
on an encrypted prepared cut. The issuer has the clear
gap and projected unary operands. Equivalent security,
production tails and encrypted preparation remain open.
[Frozen campaign](../batches/143-terminal-broadcast-headroom.md) ·
[Raw paired receipt](../../benchmarks/batch-143-bin-local-broadcast-raw.json)

## Decision trail

| Batch | Intervention | Outcome |
| --- | --- | --- |
| 139 | F25 field, original B136 Q/P and unchanged direct kernel | Both packets match every slot through the local gather. The native Q0 mask first loses all 16,384 residues. |
| 140 | Fast head index, signed scaled mask, then wider Q | The signed lift has norm 1,495,138 versus 9,269,968,993 for the former unsigned lift. Both profiles still fail at the mask. Wider Q lowers the occupied pre-gather phase residual from 2,966 to 161. Its Q0 rotations increase the post-gather residual from 7,412 to 13,676. |
| 141 | Wider P with Q fixed, then two-key composition | Direct and composed each pass all stages in both packets under one fresh key per arm. The composed arm needs 16,779,622 B of reusable key wire versus 29,364,038 B for direct. |
| 142 | Four fresh paired blocks | BGV is faster in all four. The first occupied packet and the last warmup fail. Its speed is unqualified. The warmup passes through the mask and row swap before the broadcast loses residues. |
| 143 | Wider Q0 and P at the same word and limb counts | Four fresh paired blocks and eight additional diagnostic key draws pass. The archived terminal phase residual peaks at 5,251,371,433 versus a sufficient centered guard of 12,032,958,864. |

The B140 signed mask follows directly from the new column
order `head+4*query+128*feature`. For `Y=X^2048` and a
primitive order-16 root `ζ`, the mask on this eight-term
subring is `8^-1 ∑ₖ(ζ^k+ζ^-k)Y^k`, with `k=0..7`.
At the eight odd powers of `ζ`, the geometric sums select
only `ζ` and `ζ^-1`. Those are the head-zero slots in each
row. The signed polynomial lift of `d=4,651,856` times the
mask has seven nonzero coefficients. Preparing the right
operands and mean with the compensating `d^-1` gives an
ordinary scale-one output after masking. The exact witness
changes the plaintext lift, never the represented gate.

The ordinary BGV decoder centers `tφ` modulo Q0 before
reducing modulo t, where `φ` is the polynomial ciphertext
phase. An unscaled centered phase residual of at most
`(floor(Q0/2)−(t−1))/t` rounded down is sufficient at the
ordinary scale, allowing for the canonical reference
coefficient. The mask multiplies incoming residuals before
this reduction. B141 and B143 use independent keys. Their
checks distinguish observed stage boundaries and the
guard is conditional on the measured norm.
[Exact slot oracle](../../experiments/stories_bin_local_fold.py) ·
[Independent review](../reviews/batches-139-143-independent.md)

## Cost at the measured cut

| Metric on the occupied packet | Composed F25 BGV | Paired-complex CKKS |
| --- | ---: | ---: |
| Median process CPU for online evaluation | 64.884 ms | 185.642 ms |
| Median online wall time | 64.794 ms | 183.847 ms |
| Median issuer preparation CPU | 11.077 ms | 9.058 ms |
| Median allocated bytes during online evaluation | 16,666,512 | 99,668,112 |
| Serialized reusable key bank | 16,779,622 B | 20,449,150 B |
| Serialized request and reply | 4,196,976 B | 3,147,128 B |
| Serialized bank, first request and reply | 20,976,598 B | 23,596,278 B |
| Maximum observed scalar error in the timed packets | 0.000312490 | 0.000297875 |

The measured median paired ratio for preparation plus
online CPU is 0.389553. BGV materializes 6,422,528 B of
public coefficient operands separately. Its median key
generation and public operand preparation CPU are 29.151
and 14.387 ms, respectively. CKKS key generation is
38.660 ms. Setup includes different public work. The
allocation measure is churn within the online interval.
Peak resident memory remains open.

For `n` packets under one bank, the BGV wire difference
is `-3,669,528 + 1,049,848 n` bytes. BGV saves wire through
three packets and sends more from four onwards. The two
lookup keys use offsets 512 and 2,048, with six composed
rotations at Q2 and six more for the Q1 nibble fold. Total
work is 20 Galois actions and five ciphertext products.
The generic iterative-baby and giant Horner schedule is
prior art. The result combines it with the shorter field,
the signed head mask and the measured guarded profile.
[Halevi–Shoup, §§4.5 and 6.3](https://www.shoup.net/papers/matmul.pdf#page=11)

This ranking pertains to the native word codec. A modeled
common fixed-modulus bit codec with each coefficient stored
in its own prime bit width would put bank plus one packet
at 19,857,408 B for B143 and 13,795,328 B for CKKS before
headers. The count multiplies each active prime's bit
length by two polynomial components and the ring degree,
and also by the recorded digit rows for gadget keys. This
codec is an unmeasured cost comparison.

Both arms use fresh standard degree-16,384 ring keys.
Their maximum exposed QP products have base-two logarithms
about 240 and 328.413, respectively. The banks contain
quadratic same-key relinearization and automorphism-dependent
messages. Compared wire size and ordinary ring parameters
leave joint KDM and concrete security equivalence open.
[Native Lattigo key generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go) ·
[Ordinary parameter guidance](https://cic.iacr.org/p/1/4/26/pdf#page=12)

## Reproduction

Build one local package test binary from the repository
root. Use a fresh receipt path per run. B139, B140 and
B142 reproduce failed accuracy gates with nonzero exits.
Ciphertexts and keys use fresh randomness.

```sh
mkdir -p .check/bin-local-native
cd experiments/quantized
GOMAXPROCS=2 go test -c -o ../../.check/bin-local-native/quantized.test
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
out="$PWD/../../.check/bin-local-native"
MOLLU_B139_RECEIPT="$out/b139.json" "$out/quantized.test" -test.run '^TestBatch139BinLocalDirect$' -test.v -test.count=1
MOLLU_B140_MODE=compact MOLLU_B140_RECEIPT="$out/b140-compact.json" "$out/quantized.test" -test.run '^TestBatch140BinLocalCompactMask$' -test.v -test.count=1
MOLLU_B140_MODE=headroom MOLLU_B140_RECEIPT="$out/b140-headroom.json" "$out/quantized.test" -test.run '^TestBatch140BinLocalCompactMask$' -test.v -test.count=1
MOLLU_B141_MODE=direct MOLLU_B141_RECEIPT="$out/b141-direct.json" "$out/quantized.test" -test.run '^TestBatch141BinLocalWideSwitch$' -test.v -test.count=1
MOLLU_B141_MODE=composed MOLLU_B141_RECEIPT="$out/b141-composed.json" "$out/quantized.test" -test.run '^TestBatch141BinLocalWideSwitch$' -test.v -test.count=1
MOLLU_B142_RECEIPT="$out/b142.json" "$out/quantized.test" -test.run '^TestBatch142BinLocalCPU$' -test.v -test.count=1
MOLLU_B143_RECEIPT="$out/b143.json" "$out/quantized.test" -test.run '^TestBatch143BinLocalBroadcast$' -test.v -test.count=1
cd ../..
python3 -m experiments.replay_bin_local_native
```

The next application threshold is to reduce per-packet
wire without relaxing output fidelity, then account for
producing the factors from encrypted model state. Replacing
the four local cubic weights with two affine weights in
smaller bins is the next finite screen. Preserve B143 and
paired CKKS as measured controls.
