# Batch 105 independent check

I replayed the published receipt against the local compiled
binary and regenerated its accepted and failed classifications.
The normalized gaps, per-head Chebyshev coefficients, Q chain
and serialized relinearization bank match the archived comparator.
With the actual five power-stage primes, the logarithm of the
input scale that gives a T32 scale of `2^34` is
`(34 + 16 log₂ Q19 + 8 log₂ Q18 + 4 log₂ Q17 + 2 log₂ Q16 + log₂ Q15) / 32`.
Its evaluated value is 35.02835980456. The actual logged T32
scales are about `2^1.092486` and `2^34` in the nominal
and tuned arms. Using the recorded active levels gives
233,832,448 modeled singleton row words.
[Replay](../../benchmarks/batch-105-packed-odd-gap-replay.json) · [Raw stages](../../benchmarks/batch-105-packed-odd-gap-raw.json)

The Go runner checks every physical output slot. The archived
vectors retain the extremal replica witnesses required for the
independent clear-fit check. This replay has no complete slot
dump from which to recompute the observed maximum independently.
The four passing tuned gates are evidence about the stated
pre-encoded input, with a trusted value and output projection.
An encrypted producer must still deliver the tuned scale.

The warmup call ignores its returned error. The timed actions and
output checks retain their errors and metadata. Development jobs
may overlap the unreserved process. The median timing describes
the local gate and carries no whole-layer performance claim.
[Measured boundary](../batches/105-packed-odd-gap-gate.md) · [Instrumented backend](../../experiments/quantized/stories_odd_gap_gate_test.go)
