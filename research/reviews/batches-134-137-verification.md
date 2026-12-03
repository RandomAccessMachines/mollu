# Verification of Batches 134–137

The local verification ran on Apple M1 Max, macOS 27.2.1
ARM64, Go 1.25.2, Lattigo v6.2.0, Lean 4.29.1,
Python 3.12.10 and NumPy 2.3.5. Processes with CPU timing
ran separately from Lean and Go builds. No qualifying
reservation was recorded for these diagnostic timings.

- `tools/verify.sh` passed on macOS ARM64. It exercised
  Lean build, kernel replay, axiom audit, the four added
  theorem interfaces, frozen previous interfaces, exact and
  archived replays, 67 Python unit tests, and both Go suites.
- `tools/check-independent.sh` passed on the same host.
  The pinned exporter and Nanoda independently checked
  32,799 declarations with zero errors and reported
  `propext`, `Quot.sound` and `Classical.choice`.
- The optional encrypted Go collectors were run explicitly.
  B135 and B137 passed all sampled numerical and metadata
  gates. The initial and wider B136 pilots returned exit 1
  with exact failures first at `weighted_raw` and
  `head_local`, respectively. These two records are
  untimed and are rejected by the collector gate.
- The archived B137 replay rejected a wrong Q output
  level, an incomplete physical slot count and an inserted
  NaN in three separately mutated temporary receipts.
- `GOOS=linux GOARCH=arm64 CGO_ENABLED=0 GOMAXPROCS=2 go test -c`
  cross-compiled the quantized Go tests. The fresh encrypted
  campaigns ran locally on macOS. The preceding exact
  commit `6dff150` passed both hosted verification jobs.
  [Preceding hosted jobs](https://github.com/RandomAccessMachines/mollu/actions/runs/47047245682)

[Reproduction](../decisions/batches-134-137.md#reproduction) · [Independent review](batches-134-137-independent.md)
