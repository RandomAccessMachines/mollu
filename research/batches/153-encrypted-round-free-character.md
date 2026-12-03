# Batch 153 · Encrypted F30 single-value contraction

Freeze after the B152 fixed profile passes all finite
features, at starting Git revision `1ea6ef8` with
B148–152 evidence in the worktree. Use its first splitting
prime `3,065,085,953` at N=16,384 and its fixed F30 table.
Keep the B150 ciphertext Q/P basis, sampler, native key
caps, 32-query workload, and `1/2000` maximum model error.
The fit, field, phase and performance decisions remain
separate. Compare the same prepared cut and physical
lanes with B145 affine BGV and B137 paired-complex CKKS.
Those controls retain their measured fields and moduli.

Issue the B151 one-product representation using the
B152 arithmetic. The rounded signed local gap `H` sits
in the odd coefficient grades of the high selector. Its
even grades use one on the selected row. After the first
relinearization and rescale, fold coefficients natively.
Add `u+R128u` to combine the two affine terms before the
character layer. Apply the three signed monomial actions
to that one periodic image as in B150. Multiply by the
single quarter-dual Q1 value operand for `D=U−V`. Keep
the separately recorded degree-two product, relinearize,
rescale, add the F30 scale-one mean, and apply the same
native head sum. No rounded `DH/256` ciphertext is issued.
The four encrypted requests contain the two prepared
selectors, one value difference and one mean.

Before timing, check exact independently reconstructed
slots at every arithmetic stage on a fresh four-key
cohort with the distinct warmup and occupied packet.
The output interpretation is the centered numerator at
denominator `2^30`. Require exact residues, output
metadata and all numerical gates. Record the maximum
centered coefficient phase residual on this cohort and
compare against B152's sufficient guard. A failure closes
the fixed native profile unless the independent exact
oracle identifies an implementation mistake.

If all pass, run six fresh balanced timing blocks using
each permutation of the F30, B145 and paired CKKS arms.
Measure process CPU and wall time inside the encrypted
cut only. Report separate issuer CPU, total allocated
bytes in the timed interval, actual serialization, setup
and key bank. Use uninstrumented ciphertext evaluation
in timed BGV packets and the same CKKS traced control as
B150. The practical timing target is median paired CPU
at most 0.95 of CKKS with wins in every block. The
analogous paired target against B145 is a separate test
of improvement over the prior BGV control. Run and label
diagnostic timings without a reserved CPU window.

Predicted at the frozen key caps and limbs are 20 Galois
actions, three unit-L1 monomial products, two encrypted
products and two each of relinearization and rescale.
The bank is 15,206,398 B. Two Q2 selectors, the Q1 value
operand and Q0 mean total 2,360,648 B, plus 262,462 B
for the reply. Compare actual native word wire and keep
any prime-bit packing cost as a separate model. The
issuer still knows `H`, bin and projected values. Testing
an encrypted producer and the next layer remains required
for a model-level advantage. Wider `t` and different keys
leave matched security open.
[B152 finite profile](152-round-free-f30-grid.md) ·
[B150 native phase and controls](150-character-affine.md) ·
[Exact character theorem targets](150-character-contraction-theorems.md)

## Outcome

All eight diagnostic packets and twelve additional
timing-campaign packets pass exact release and model
accuracy. The pilot checks all twelve stages in both
packets per key. Its worst terminal phase residual is
130,530 against the sufficient 376,146,548 margin. It
uses the realized 32-bit field with one dual-weight
ciphertext. The native paid circuit uses one encrypted
value product after the selector product. Maximum
absolute model error on the occupied packet is
0.0003166374.

| Occupied packet metric | F30 one-product BGV | B145 affine BGV | Paired CKKS |
| --- | ---: | ---: | ---: |
| Median online process CPU | 66.379 ms | 61.688 ms | 184.337 ms |
| Median issuer process CPU | 12.975 ms | 7.821 ms | 9.469 ms |
| Median issuer plus online process CPU | 79.921 ms | 69.512 ms | 193.977 ms |
| Median online allocation churn | 17,845,276 B | 14,563,304 B | 99,927,880 B |
| Actual native bank | 15,206,398 B | 15,206,526 B | 20,449,150 B |
| Native request and reply | 2,623,110 B | 3,147,732 B | 3,147,128 B |
| Native first packet plus bank | 17,829,508 B | 18,354,258 B | 23,596,278 B |

Median paired ratios are 0.361280 against CKKS and
1.079657 against B145. The F30 arm beats CKKS in every
block and misses the B145 latency target. It saves
524,018 B per native packet against CKKS and also
uses a smaller bank. For B145 the trade is 524,622 fewer
bytes per packet with higher CPU time in both the
issuer and online phases. These timings are diagnostic
and the CKKS control retains its timed operation trace.
Allocation churn measures bytes allocated during that
interval. Peak residency remains open.

The public prepared coefficient operands occupy
7,077,888 B and the issuer's root array holds 131,072 B.
The serialized bank contains 15,204,352 B of coefficient
payload plus native headers. These quantities measure
different storage boundaries.

Under a common modeled prime-bit coefficient encoding,
F30 would use 14,393,344 B of keys and 2,478,080 B per
packet. The CKKS control would use 12,050,432 B and
1,744,896 B respectively. That encoding omits headers,
compression work and any format-specific savings. Its
byte ranking differs from the measured native codec.

Retain the F30 character path as the strongest native
wire and sampled phase result on the prepared cut. The
faster B145 implementation remains the primary BGV CPU
control. Producing the selectors, local coordinate and
value operands from the same encrypted upstream input
and executing a subsequent model layer remain open.
Same-workload security equivalence and production error
tails are unresolved.
[Raw pilot](../../benchmarks/batch-153-round-free-character-pilot-raw.json) ·
[Balanced raw](../../benchmarks/batch-153-round-free-character-campaign-raw.json) ·
[Replay](../../benchmarks/batch-153-round-free-character-replay.json)

### Input residue obstruction

The synthetic admitted words `−1` and `1024t−1` have
the same single residue modulo the realized F30 field.
With difference `D=8192` and mean zero, their exact
F30 numerators are 16,384 and 478,519,296. No decoder
of just that residue can be within `1/2000` of both
fixed-point values. The obstruction concerns the
single-residue input schema and a synthetic pair in
the admitted interval. The replay also checks the
retained address and nearest-even bit formula on all
264 B132 gap words. A valid encrypted producer must
preserve enough high and rounding information.
[Exact witness and bit replay](../../benchmarks/batch-153-round-free-character-replay.json)

## Reproduction

The measured environment is Apple M1 Max, macOS 27.2.1
arm64, Go 1.25.2 and Lattigo v6.2.0. Use a fresh receipt
path per mode. B132 and B152 inputs are bound by hashes
and encryption uses fresh entropy in each arm.

```sh
out="$PWD/.check/b153-reproduction"
mkdir -p "$out"
python3 -B -m experiments.stories_round_free_character_native --native-fixture > "$out/expected.json"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
go test -c -o "$out/quantized.test"
MOLLU_B153_MODE=pilot MOLLU_B153_EXPECTED="$out/expected.json" MOLLU_B153_RECEIPT="$out/pilot.json" \
  "$out/quantized.test" -test.run '^TestBatch153RoundFreeCharacter$' -test.v -test.count=1
MOLLU_B153_MODE=campaign MOLLU_B153_EXPECTED="$out/expected.json" MOLLU_B153_RECEIPT="$out/campaign.json" \
  "$out/quantized.test" -test.run '^TestBatch153RoundFreeCharacter$' -test.v -test.count=1
```

Replay the archived stage and timing evidence from the
repository root with
`python3 -B -m experiments.replay_character_layout --round-free`.
