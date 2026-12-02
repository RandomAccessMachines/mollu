# Batch 017 verification

Local verification ran on Apple M1 Max, macOS 27.2.1 build
26B131, ARM64. The pinned Lean 4.29.1 toolchain, Go 1.25.2,
Lattigo v6.2.0 and Python 3.12.10 were used. All checks ran
outside the cooperative timing reservation.

- `tools/verify.sh` passed the Lean build and kernel replay,
  axiom audit, statement snapshot, exact references and complete
  registry, both Batch 017 artifact replays, 44 Python tests
  and the default Go suite. The first aggregate statement replay
  exposed a pretty-print difference for the new dependent binder.
  The snapshot now uses the pinned printer's output and every
  previous statement is preserved. The frozen mathematical
  statement and proof are unchanged.
- `tools/check-independent.sh` passed. Nanoda checked 21,796
  declarations in the registered closure and the new theorem
  uses only propext, Classical.choice and Quot.sound.
- `go vet -p=2 ./...` and `go mod verify` passed. The default
  Go suite also passed as a Linux ARM64 executable run in a cached
  Ubuntu 24.04 container. The full-ring campaign ran on macOS.
  Its numerical and memory evidence passed independently of the
  timing exclusion. Replaying the archived evidence does not
  launch an encrypted campaign.

[Theorem statements](../theorem-statements.txt) ·
[Axiom inventory](batch-017-axioms.json) ·
[Independent review](batch-017-independent.md) ·
[Numerical and timing disposition](../decisions/batch-017.md)

~~~sh
LEAN_NUM_THREADS=2 tools/verify.sh
LEAN_NUM_THREADS=2 tools/check-independent.sh
(cd experiments/ckks && GOMAXPROCS=2 go vet -p=2 ./... && go mod verify)
(cd experiments/ckks && GOMAXPROCS=2 GOOS=linux GOARCH=arm64 CGO_ENABLED=0 \
  go test -p=2 -c -o ../../.check/ckks-batch017-linux-arm64.test .)
docker run --rm --pull=never --cpus 2 --memory 2g -e GOMAXPROCS=2 \
  -v "$PWD/.check/ckks-batch017-linux-arm64.test:/mollu-ckks.test:ro" \
  ubuntu:24.04 /mollu-ckks.test -test.count=1
~~~
