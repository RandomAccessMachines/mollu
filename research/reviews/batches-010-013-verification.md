# Local verification record · Batches 010–013

On Apple M1 Max, Darwin ARM64, macOS 27.2.1 (26B131), Lean 4.29.1,
Go 1.25.2, Lattigo v6.2.0 and Python 3.12.10, `tools/verify.sh`
passed. This includes Lake, Lean kernel replay, the axiom audit,
theorem snapshots, the exact primitive references and mode replay,
18 Python unit tests, and the complete default CKKS Go suite. All 64
registered starting signatures remain unchanged. New claims retain
their frozen purposes and the independent review records the separate
degree change in the exact experiment.
[Proof inventory](batches-010-013-axioms.json) · [Statements](../theorem-statements.txt) · [Reviewed experiment revision](batch-013.md)

`tools/check-independent.sh` passed with lean4export
`6f4e21dd70c3c11d7fbd07d39e3192792c657448` and nanoda
`68d5ca9db226849b41a6fff59d796ff19d0a8840`. Nanoda independently checked
the exported closure of 19,610 declarations. Only `propext`,
`Quot.sound` and `Classical.choice` occur as foundational axiom
dependencies. The closure size is an audit measurement.
The Go module separately passed `GOMAXPROCS=2 go vet -p=2 ./...`
and `go mod verify`.

The final default CKKS Go test suite also passed in local Ubuntu 24.04
ARM64, using the host cross-build and a cached arm64 container image. The
Lean and nanoda execution reported above ran on macOS.
Reproduce the Linux test with the current directory at the repo root
before the first subshell.

~~~sh
mkdir -p .check
(cd experiments/ckks && GOMAXPROCS=2 GOOS=linux GOARCH=arm64 CGO_ENABLED=0 \
  go test -p=2 -c -o ../../.check/ckks-batch013-linux-arm64.test .)
docker run --rm --pull=never --cpus 2 --memory 2g -e GOMAXPROCS=2 \
  -v "$PWD/.check/ckks-batch013-linux-arm64.test:/mollu-ckks.test:ro" \
  ubuntu:24.04 /mollu-ckks.test -test.count=1
~~~

The full-size two-35 replay, separate ablation, native/asymmetric pilot,
strict independent-draw recheck, isolated switches, and two-cycle
refresh ran on the macOS host in their specified experimental scopes. Their raw
files contain actual execution labels, prime lists, retained levels,
sample errors, and the explicit sampling or seed strategy.
[Protocol, commands and deployment evidence](../decisions/batches-010-013.md)

The hosted verification workflow for starting revision `d9269d6` failed
on lean-action installation in the macOS job after an HTTP 618 response.
The Linux matrix job was cancelled. The new verification here consists
of the local runs listed above.
[Starting hosted workflow](https://github.com/RandomAccessMachines/mollu/actions/runs/46715346391)
