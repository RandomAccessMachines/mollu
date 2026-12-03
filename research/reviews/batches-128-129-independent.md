# Independent review of Batches 128–129

Independent replay reproduced all 512 lookup words and 512
weighted-head words per B128 arm, all 64 encrypted mean
words and both arms' 64 final residues. All head and mean
phases sum exactly to the corresponding final phases. The
bundle's largest final error is 0.1081048 cells and the
separate profile's is 0.0061528. The address range of the
actual shared short inputs relative to the chart is `[-7,5]`.
Both evaluators actually receive those shared short inputs,
prepared operands and ring-switch material. The archived
trusted input address is common to both arms. The decoded
lookup results independently check how each evaluator used it.

The timing review reproduced balanced order, the median
paired CPU ratio of 0.782869, both key-block medians, and
the 82,575,360-byte bank-size difference. Two key draws
are independent, with four within-key input timings each.
Both banks were resident in the test process, so the reported
deployment bank counts are the bytes of the required
subsets. The prepared payload and peak process memory are
different quantities. The runner retains individual times
and reports cumulative allocations. No per-stage timing
or per-arm RSS was measured in this campaign.

The review found that a constructed receipt could omit a
short fingerprint or carry a nonfinite timing value. The
validator now rejects those cases and an independently
tampered final phase. The measured receipt passes unchanged.
[Regression](../../experiments/test_field_bridge.py) · [Raw](../../benchmarks/batch-128-deep-field-value-raw.json)

The independent exact B129 sweep reproduced the shift-28
result on the nine-pair fixture and found the held-out
violation at `(432,141)`, feature 37. Direct Cartesian
enumeration gives the exact archived failure fraction. The
larger scan at shift 27 matched the integer hull and peak
witness across two NumPy versions on macOS arm64. This
direct test covers every token pair and admits all per-head
address choices in the window. Its reference is computed
binary64. The stored outward comparison does not certify an
independent real-number model or any encrypted noise law.
[Witness](../../benchmarks/batch-129-held-out-witness.json) · [Full-grid result](../../benchmarks/batch-129-full-grid-r27.json)

The carrier comparison uses actual distinct field primes.
It does not use ordinary CRT width to count RLWE levels or
predict error amplification. The balanced cover contains
larger products than the sampled passing bundle and needs
its own test. Joint key security, encrypted operand production,
and a fair complete performance result against packed CKKS
remain open. Fixed-point rounding and CRT are established
methods. The contribution here is their quantitative consequence
for the specified trained model and prepared encrypted layout.
