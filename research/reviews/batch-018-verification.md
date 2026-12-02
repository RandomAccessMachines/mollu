# Batch 018 verification

The local platform was Apple M1 Max, Darwin ARM64, macOS 27.2.1
build 26B131. It used Lean 4.29.1, Go 1.25.2, Lattigo v6.2.0
and Python 3.12.10.

- The local Lean build and kernel replay passed, including
  `Mollu.ConsumerDemand`. The axiom audit covers the new registered
  claims. The first integrated snapshot comparison identified an
  ordering difference for the new theorem group. The snapshot now
  matches the pinned toolchain's output. A comparison removing
  only that group preserves every preceding theorem statement.
- The Lean executable and independent Python oracle agree on all
  128 capped schedules, including the full current consumer-audit
  inventory. The access receipt and historical Batch 017 campaign
  replay passed. The local Python suite passed all 45 tests.
- Focused local Go tests passed for the balanced order, failure
  classification, decoded capacities, native prefix equality and
  the small full pipeline. Both small and N32768 tagged access
  diagnostics executed successfully. The full run is untimed and
  uses its own source overlay.
- The four-arm stock executable was built before the reserved
  window request. It was uninstrumented and was never launched
  for this batch's balanced protocol. The recorded failure is
  availability, with zero started attempts.

[Axiom inventory](batch-018-axioms.json) ·
[Independent review](batch-018-independent.md) ·
[Outcome and reproduction](../decisions/batch-018.md)

The standard workflow runs the full `tools/verify.sh` gate. The
standalone kernel command is `tools/check-independent.sh`.
The focused Go, Python and full-ring commands are in the
[continuation](../continuation.md) and the
[diagnostic instructions](../constructions/native-consumer-access.md).
