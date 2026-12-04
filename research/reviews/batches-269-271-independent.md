# Independent check of the coefficient ingress

The review covers the B269 exact model and compiled native
sources `5d684ca6c8a904c40d70240b9c050fd3397e9f5c` and
`6b0e36006b3001bfe82ba3fe8fb30bd930263981`. I replayed the exact
B269 witness and both archived native receipts with Python 3.12.12
on Darwin ARM64. A second reviewer inspected the B271 Go operations
and the matching consumer records separately from the author.
[B269 specification](../batches/269-periodic-rms-spec.md) ·
[B270 protocol](../batches/270-low-diagonal-rms-spec.md) ·
[B271 protocol](../batches/271-paid-scale-rms-spec.md)

For B269, the selected roots have exponents that run through
`1 mod 4`. Their geometric sum vanishes for each nonzero exponent
below the degree except the monomial that takes value `i`
in every slot. This gives the two claimed mean coordinates.
The alternating inputs have an identical energy mean. As a
separate numerical check, evaluating the three positive inverse
roots at 70 decimal digits gives a mean separation of
`0.08261356595` and a mandatory error of at least `0.01173854868`
at one normalized-residual witness at that numerical precision.
The exact rational lower bound in the construction is smaller
and suffices. The carry counterexample uses actual centered
component representatives and its extra coefficient vanishes
modulo 17. It concerns the inference from low phase to high
phase support. It does not rule out an ingress that constrains
the ciphertext components themselves. [Exact B269 evidence](../../benchmarks/batch-269-periodic-rms.json)

B270 rejects both residuals before creating a diagonal matrix
or issuing a refresh key. Its passing Go test is a successful
reproduction of the failure at the candidate accuracy gate.
It provides no evidence on the skipped transform or ScaleDown.
[B270 native log](../../benchmarks/batch-270-low-diagonal-rms.log)

In B271 the shared input branch creates the Q1 residual by
dropping Q2 without rescale and checks the retained words. The
other branch checks the physical multiplication by `k`, then
executes stock rescale through Q2. Independently,
`q2−1024k=1`, so the lane-corrected square scale is exactly
`2^41(1−1/q2)` before backend representation. The strict
ratio-eight entry doubles all Q0 words on the tagged clone.
Decoding the raw signed little-endian arrays independently
gives doubled centered peak numerators `3090995872963686`,
`3090962695815340`, `3090994071170848`, and `3090998648033418`
in draw and arm order, all with denominator `36028797017456641`
and strictly inside `1/8`. The array entry checks are sampled.
ModUp and sparse CtS remain next gates. [B271 Go source](../../experiments/quantized/stories_b271_paid_scale_test.go) ·
[B271 raw artifacts](../../benchmarks/batch-271-paid-scale-rms-raw.json)

Independently taking the maximum cap over the two arm demand
lists in each receipt yields five Q0, ten Q1 and four Q2 objects.
Rotation 16 is Galois 12225 and appears only once at Q1 in each
bank. Summing the coefficient geometry gives 15,466,496 B.
Actual seeded object lengths sum to 7,736,576 B and each matched
request/reply packet totals 2,361,698 B. The largest ordinary
source basis has `log2(QP) = 201.0000003865`. This accounting
does not measure process residency, establish a security level,
or qualify a refresh. [B271 ledger](../batches/271-paid-scale-rms.md)

```sh
python3.12 -B -m experiments.stories_b269_periodic_rms --verify
python3.12 -B -m experiments.replay_b270_low_diagonal | diff - benchmarks/batch-270-low-diagonal-rms-replay.json
python3.12 -B -m experiments.replay_b271_paid_scale | diff - benchmarks/batch-271-paid-scale-rms-replay.json
```
