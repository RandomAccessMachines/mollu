# Batch 015 verification

The local host was Apple M1 Max, macOS 27.2.1 build 26B131, ARM64.
Mollu's starting `f842066` GitHub run passed on macOS and Ubuntu.
The encrypted full-ring layout and two-cycle campaigns in this
batch ran on macOS with Go 1.25.2 and Lattigo v6.2.0. Both complete
confirmation attempts passed their ciphertext gates. Their
overlapping CPU windows are excluded from confirmatory timing.
[Starting hosted run](https://github.com/RandomAccessMachines/mollu/actions/runs/46767223449) · [Measurement isolation](../decisions/batch-015.md#measurement-isolation)

- `tools/verify.sh` passed locally with Lean 4.29.1 and pinned Mathlib.
  The Lean kernel replay, assumptions audit and theorem snapshot
  comparison passed. The snapshot diff adds only
  `Mollu.SparseReturnLowering.lower_integer_phase`. The integer
  witness, the independent diagnostic artifact replay, the 18 Python
  tests and the default CKKS Go tests passed.
- `tools/check-independent.sh` passed locally. Nanoda accepted the
  exported dependency closure using propext, Classical.choice and
  Quot.sound. The axiom inventory records the dependencies of the
  new exact negacyclic lowering theorem.
- `go mod verify`, `GOMAXPROCS=2 go vet -p=2 ./...` and the
  targeted small two-cycle test passed on macOS. Both small workflows
  exercised the isolated worker and accepted the actual output,
  including the P0 return paired with grouped Trace.
- The default CKKS suite passed in a local Ubuntu 24.04 ARM64
  container using a cross-built Go binary. This is a portable
  correctness check. The Lean and nanoda runs used macOS. The
  full-ring timing artifacts are macOS data.

[Frozen statements](../theorem-statements.txt) · [Axioms](batch-015-axioms.json) · [Independent review](batch-015-independent.md)

~~~sh
LEAN_NUM_THREADS=2 tools/verify.sh
LEAN_NUM_THREADS=2 tools/check-independent.sh
(cd experiments/ckks && GOMAXPROCS=2 go vet -p=2 ./... && go mod verify)
(cd experiments/ckks && GOMAXPROCS=2 GOOS=linux GOARCH=arm64 CGO_ENABLED=0 \
  go test -p=2 -c -o ../../.check/ckks-batch015-linux-arm64.test .)
docker run --rm --pull=never --cpus 2 --memory 2g -e GOMAXPROCS=2 \
  -v "$PWD/.check/ckks-batch015-linux-arm64.test:/mollu-ckks.test:ro" \
  ubuntu:24.04 /mollu-ckks.test -test.count=1
~~~
