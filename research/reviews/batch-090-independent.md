# Batch 090 independent review

## Comparison and accounting

The runner uses the same whole-layer constructors and executable
as the two-profile Batch 088 qualification. It binds the successful
qualification by exact artifact SHA-256, source digest and executable
digest. The schedule starts from a newly encrypted version of the same
public embedding in each Q basis. A ternary coefficient secret is
drawn once per block and lifted into both parameter chains. The
dedicated warmup inputs are disjoint from the qualification and timed
rosters. Start order alternates within each draw and across the four
first pairs. This gives six pairs per first-arm stratum and four
independent secret draws. [Frozen protocol](../batches/090-restored-commuted-cpu.md) ·
[Qualified plans](batch-088-independent.md)

Both measured paths call the complete server evaluator with both
residuals and the ordinary suffix. The wall interval surrounds that
call. Process user and system counters bracket it with small timing
bookkeeping on each end. The allocation and GC deltas surround those
CPU reads. Input encryption, response encoding, key issuance and
trusted correctness checks occur outside the measured operation.
Both timed arms finish before the runner verifies the input digests
and checks either output in every physical slot. The observed peak
RSS covers the process with both banks, prepared data, setup, warmup
and diagnostics. Serializing a key bank to `io.Discard` verifies its
writer size. A separately deployed worker is needed to measure per-
arm resident memory. [Go runner](../../experiments/quantized/stories_restored_cpu_test.go)

The replay uses exact ratios of the recorded integer nanoseconds for
the paired medians and decision. The frozen descriptive target needs
at least 5% lower paired median user-plus-system CPU, three favorable
key draws, no wall median regression, and at least 5% lower key or
wire bytes with no increase in either. CPU time and wall time are
distinct metrics. Repetitions under each of the four keys are paired
within that draw. The observer records process snapshots without a
cooperating reservation, so the comparison stays diagnostic.
[Acceptance replay](../../experiments/stories_restored_cpu_replay.py)

## Blocked outcome

Batch 088 rejected the commuted arm on token 128 in both key draws.
The earliest failing checkpoint was the level-zero FFN in both
cases. The required successful receipt is unavailable, so the
timed campaign never started. There are no observed CPU ratios,
wall ratios, allocation changes or process peak RSS for this
comparison. Batch 088 supplies the key and wire geometry used by
the timing manifest. [Independent qualification result](batch-088-independent.md)

I ran a synthetic passing receipt through the replay with four draws,
twelve timed pairs and four warmup pairs. Its exact median CPU ratio
and the two six-pair order strata were reproduced, and timing
eligibility remained false. An explicit numerical failure retained
its failed outcome. Twelve mutations of the qualification binding,
pair order, warmup instrumentation, packet identity, time and
allocation counters, nonfinite accuracy, source, reservation and
process metadata were rejected. The replay also rejected a proposed
timing receipt bound to a failed qualification. These checks verify
the acceptance code. They supply no latency or resident-memory result.
