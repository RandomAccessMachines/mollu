# Batch 016 verification

Local verification ran on Apple M1 Max, macOS 27.2.1 build 26B131,
ARM64. The pin is Lean 4.29.1 and the encrypted module uses Go 1.25.2
and Lattigo v6.2.0. The reviewed starting hosted head
`8a9990c` passed the macOS and Ubuntu jobs before this batch.
[Baseline run](https://github.com/RandomAccessMachines/mollu/actions/runs/46777483552)

- `tools/verify.sh` passed with the library build and Lean kernel
  replay, declaration axiom audit, theorem snapshot comparison, and
  executable witnesses. An insert-only comparison against the old
  snapshot preserved every prior interface and added eight reviewed
  `Mollu.TraceSchedule` targets. The Python reference models, all 44
  tests, and the default Go correctness suite passed.
- `tools/check-independent.sh` passed locally. Nanoda replayed
  21,789 declarations in the closure. The new theorem dependencies
  stay within propext, Classical.choice and Quot.sound. This is
  proof verification, with its scope fixed by the frozen statements.
- `go vet -p=2 ./...`, `go mod verify` and the focused N256
  centered-lowering differential passed. The full default CKKS
  executable also passed when cross-compiled and executed in the
  cached Ubuntu 24.04 ARM64 container. This validates the portable
  Go path. Lean and nanoda ran on macOS.
- Independent replay checked both historical diagnostics, all 128
  schedules at each fixed return basis, the N2048 encrypted
  seven-step receipt and all three new full-ring bundles. The
  eligible command accepts only the frozen bundle. The separate
  bound-exclusion command replays same-return correctness and
  storage while preserving both failed timing decisions. The
  focused tests cover the actual stale-2020 window, wrong UUID,
  executable/configuration/result hashes, missing or malformed
  observations and completion, gaps, interference, failed preflight
  freshness and a real synthetic child process.

[Theorem interfaces](../theorem-statements.txt) ·
[Axiom inventory](batch-016-axioms.json) ·
[Independent review](batch-016-independent.md) ·
[Full-ring run evidence](../decisions/batch-016.md)

~~~sh
LEAN_NUM_THREADS=2 tools/verify.sh
LEAN_NUM_THREADS=2 tools/check-independent.sh
(cd experiments/ckks && GOMAXPROCS=2 go vet -p=2 ./... && go mod verify)
(cd experiments/ckks && GOMAXPROCS=2 GOOS=linux GOARCH=arm64 CGO_ENABLED=0 \
  go test -p=2 -c -o ../../.check/ckks-batch016-linux-arm64.test .)
docker run --rm --pull=never --cpus 2 --memory 2g -e GOMAXPROCS=2 \
  -v "$PWD/.check/ckks-batch016-linux-arm64.test:/mollu-ckks.test:ro" \
  ubuntu:24.04 /mollu-ckks.test -test.count=1
~~~
