# Verification of Batches 130–133

Local runs used Apple M1 Max, macOS 27.2.1 arm64, Go 1.25.2,
Lean 4.29.1, Python 3.12.10 and NumPy 2.3.5.

- `tools/verify.sh` passed Lean build and kernel replay,
  the axiom audit, frozen interfaces, archive replays,
  67 Python tests and both native Go suites. The snapshot
  adds three `Mollu.LaneProjection` statements and preserves
  existing interfaces.
- `tools/check-independent.sh` passed with the pinned Lean
  exporter and Nanoda. It checked 32,787 declarations with
  zero errors and reported `propext`, `Quot.sound` and
  `Classical.choice`.
- The measured B130, B131 and B132 encrypted collectors ran
  locally and their receipts were checked with the actual
  executable hashes. B130 separately passed its `separate`
  gate and returned exit 1 for `bundle`. B131 passed both
  arm gates. B132 passed the all-slot terminal gate.
- The targeted B131 mask test checks the compact lane NTTs
  with centered auxiliary lifting, and compares full target
  NTT ordering against the native replication used by the
  dense key loop. A manually changed projected input phase
  was rejected by replay. B132 replay rejected an attempted
  acceptance with fewer than all output slots checked.
- B133 is an exact finite screen and measured-rate cost
  model. The ordinary repository gate repeats that screen
  and its held-out counterexample. The native four-lane
  campaign was deferred.
- The quantized Go tests cross-compiled to Linux ARM64.
  The three fresh encrypted experiments executed on macOS
  ARM64. Preceding commit `44a6a1b` completed its hosted
  Ubuntu and macOS jobs. [Preceding hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/47042861712)

[Commands](../decisions/batches-130-133.md#reproduction) ·
[Independent review](batches-130-133-independent.md)
