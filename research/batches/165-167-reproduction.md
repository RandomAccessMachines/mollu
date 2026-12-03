# Batches 165–167 reproduction

The frozen parent is `8a01b7a2c47cfc06f9631755fd053e1f13a9b113`.
The weighted worker revision is
`14ac2f18e86d86f9dc86f58bf4ddd94f1ab5623b`. The full-ring
native receipts identify the fixture, source leaves, binary,
exact primes, active key shapes and order. The runs used macOS
27.2.1 arm64 and the pinned Go 1.25.2 and Lattigo v6.2.0.
They are diagnostic. The weighted run used an actual local
cooperative exclusive lease and Prune's acknowledged hold.
None of these three drivers was bound by a host observer.
[Coordination record](../handoffs/collaborative-launch.md)

```sh
python3 -B -m experiments.projected_return_oracle
python3 -B -m experiments.replay_projected_slot_transport \
  | diff - benchmarks/batches-165-166-slot-transport-replay.json
python3 -B -m experiments.projected_trace_storage_screen \
  | diff - benchmarks/batch-166-projected-trace-storage-screen.json
python3 -B -m experiments.p47_value_split \
  | diff - benchmarks/batch-167-p47-value-split-exact.json
python3 -B -m experiments.replay_weighted_projection \
  | diff - benchmarks/batch-167-weighted-projection-replay.json
```

Compile the worker before reserving a diagnostic or formal window.
For fresh correctness runs use the same public benchmark fixtures
and new encryption draws. From the repository root:

```sh
root="$PWD"
mkdir -p "$root/.check"
out="$(mktemp -d "$root/.check/b165-167-repeat.XXXXXXXX")"
cd "$root/experiments/quantized"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB
python3 "$root/tools/research_resources.py" run --owner mollu-build \
  --kind build --cpu 2 --ram-mib 4096 -- go test -c -o "$out/quantized.test"
fixture="$root/benchmarks/batch-154-projection-fixture.json"
MOLLU_B165_FIXTURE="$fixture" MOLLU_B165_MODE=small \
  MOLLU_B165_RECEIPT="$out/slots-small.json" \
  "$out/quantized.test" -test.run '^TestBatch165PackedGainSlots$' -test.count=1
MOLLU_B166_FIXTURE="$fixture" MOLLU_B166_MODE=small \
  MOLLU_B166_RECEIPT="$out/projected-small.json" \
  "$out/quantized.test" -test.run '^TestBatch166ProjectedReturn$' -test.count=1
MOLLU_B167_B089="$root/benchmarks/batch-089-two-token-lut.json" \
MOLLU_B167_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
MOLLU_B167_FIXTURE="$fixture" MOLLU_B167_MODE=pilot \
  MOLLU_B167_RECEIPT="$out/weighted-pilot.json" \
  "$out/quantized.test" -test.run '^TestBatch167WeightedProjection$' -test.count=1
```

Use mode `diagnostic` and fresh output paths for all full-ring
tests. Use a new cooperative host window for performance
collection and retain the existing provenance rules. Prep,
wire hashes and trusted phase checks are outside online carrier
time. The archive replay rechecks counts and the recorded gates.
It does not execute a new encrypted workload.

The macOS arm64 `tools/verify.sh` gate passed with Lean 4.29.1,
Go 1.25.2, Python 3.12.10, and NumPy 2.3.5. It replayed the
registered theorem interfaces and axiom audit and ran 72 Python
tests and both Go suites. `tools/check-independent.sh` also
passed with the pinned Nanoda checker. The supplemental Trace16
oracle replay checked all 256 pinned encrypted-dot reference
positions and matched the committed exact receipt.
