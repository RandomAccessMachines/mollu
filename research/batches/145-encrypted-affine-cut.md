# Batch 145 · Two-term native affine cut

Freeze the native follow-up from `88b590e`. Use the B144
two-term coefficients and B143's N=16,384 and Q/P basis
at t=95,813,633. Keep the exact 32-query terminal contract
and the existing signed mask. The timed cut still starts
with encrypted prepared operands. The issuer knows the
B132 gap and projected unary operands. A full encrypted
producer and subsequent model layer remain outside this
comparison.

The head-fast slot index is `h+4q+128g` in each 8,192-slot
row. Write `g=2i+k` and address `I=β+256`. The two selectors
have values `[g//2 = I//16]` and `[g//2 % 16 = I%16]`.
Pre-shift the 16 signed Q2 diagonals by the corresponding
negative giant step. Use iterative babies of 256 and
giant Horner of 1,024. After the high selector product
and rescale, sum with both four-term generators and
one additional `+4096` doubling. The result is `a_k` in
each slot of grade `g`. Multiply the unshifted coefficients
by `W_(g mod 2)`, add the product with coefficients shifted
by 128 and `W_((g+1) mod 2)`, then relinearize and rescale.
Add the public-contract encrypted mean. The native head
sum, mask, row exchange and release are unchanged.

Validate exact independently derived residue hashes at
every existing B143 stage including the degree-two phase.
Use one fresh stage-diagnostic key before the timing
campaign. A failure stops the primary profile. The
distinct timing cohort uses six balanced permutations of
the affine, cubic B143 and B137 paired-complex CKKS arms,
and fresh independent key and encryption randomness per
arm. Each arm runs the fixed separate B132 warmup and
the same occupied packet. Additional affine keys are
limited to eight stage-diagnostic draws. Preserve failed
observations and avoid repeating this sample for better
accuracy. Freeze CPU, wall, preparation, allocation and
native serialized key/request/reply accounting. Require
all exact and shared `1/2000` model accuracy gates and
all metadata gates before qualifying timing. Retain the
previous practical timing rule versus CKKS of a median
ratio at most 0.95 and a speedup in every block. Report
affine/cubic separately. All timings in this batch are
diagnostic. No exclusive CPU reservation is established.

Predicted work is 19 Galois actions, three encrypted
products, two relinearizations and two rescales. The
native one-bank and one-packet forecasts are 15,206,526 B
and 3,147,732 B. The BGV profiles and CKKS expose
different banks and different maximum QP products.
The prime-width codec comparison remains a model.

[Affine specification](144-bin-local-affine-grid.md) ·
[Guarded cubic control](143-terminal-broadcast-headroom.md) ·
[Strong paired CKKS control](137-complex-panel-control.md) ·
[Composed rotation and arithmetic structure](https://www.shoup.net/papers/matmul.pdf#page=11)

## Results

The pilot matches the independent oracle at all twelve
stages for each packet. Six balanced timed blocks and
eight additional affine diagnostic keys also pass.
Across all cohorts, 30 affine packets under 15 keys,
12 cubic packets under six keys and 12 CKKS packets
under six keys meet the sampled accuracy contract. The
extra phase cohort's largest terminal centered residual
is 4,658,307,149 against the sufficient 12,032,958,864
phase margin. The finite grid covers the model error
from the approximation. The encrypted tests address
the realized noise on these draws.

| Occupied packet metric | Affine BGV | Cubic BGV | Paired-complex CKKS |
| --- | ---: | ---: | ---: |
| Median online process CPU | 61.288 ms | 64.116 ms | 183.175 ms |
| Median online wall time | 61.005 ms | 63.828 ms | 181.283 ms |
| Median issuer preparation CPU | 7.790 ms | 10.841 ms | 9.997 ms |
| Median online allocation churn | 16,596,948 B | 16,862,024 B | 102,225,120 B |
| Serialized evaluation bank | 15,206,526 B | 16,779,622 B | 20,449,150 B |
| Request plus reply | 3,147,732 B | 4,196,976 B | 3,147,128 B |
| Bank plus first request and reply | 18,354,258 B | 20,976,598 B | 23,596,278 B |
| Maximum scalar model error | 0.0003201811 | 0.0003124896 | 0.0002987404 |

The median paired affine/CKKS CPU ratio is 0.332787,
with range 0.329252–0.339731. Against the cubic cut it
is 0.951605, with range 0.945160–0.967841. All six blocks
favor affine against both controls. The batch meets the
declared diagnostic gain against CKKS. The smaller
improvement against the incumbent BGV circuit is 4.84%
by paired median. The clock measures the prepared
encrypted operations. It excludes issuer computation,
setup, serialization and trusted validation. CKKS's
operation trace records events inside its timer.

Relative to CKKS, native word wire changes by
`−5,242,624 + 604n` B for `n` packets under one bank.
It is smaller through 8,679 packets and larger from
8,680. The common prime-bit codec modeled in Batch 144
still favors CKKS. The two BGV arms share identical Q/P
bases and sampling settings with independently generated
keys. The CKKS arm uses its own profile. Joint related-key
security and peak RSS remain open, as do encrypted input
preparation and actual model successors. Retain the affine
cut as the strongest measured BGV control on explicitly
prepared data.
[Pilot](../../benchmarks/batch-145-bin-local-affine-pilot-raw.json) ·
[Balanced campaign](../../benchmarks/batch-145-bin-local-affine-campaign-raw.json) ·
[Paired statistics](../../benchmarks/batch-145-bin-local-affine-replay.json) ·
[Independent review](../reviews/batch-145-independent.md)

## Reproduction

The raw runs used Go 1.25.2 and Lattigo 6.2.0 on macOS
27.2.1 arm64, Apple M1 Max. The B132 roster and model
inputs are frozen by digests. Fresh keys and masks draw
fresh entropy, with no public seed. The balanced order
is recorded in the raw receipt.

```sh
out="$PWD/.check/b145-reproduction"
mkdir -p "$out"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
go test -c -o "$out/quantized.test"
MOLLU_B145_MODE=pilot MOLLU_B145_RECEIPT="$out/pilot.json" \
  "$out/quantized.test" -test.run '^TestBatch145BinLocalAffine$' -test.v -test.count=1
MOLLU_B145_MODE=campaign MOLLU_B145_RECEIPT="$out/campaign.json" \
  "$out/quantized.test" -test.run '^TestBatch145BinLocalAffine$' -test.v -test.count=1
```

From the repository root, replay the archived receipts with
`python3 -B -m experiments.replay_bin_local_affine --summary`.
