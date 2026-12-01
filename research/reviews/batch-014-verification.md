# Batch 014 verification

Local host is Apple M1 Max, macOS 27.2.1 (26B131), ARM64. The
dependency set is Lean 4.29.1, pinned Mathlib, Python 3.12.10,
Go 1.25.2 and Lattigo v6.2.0. The baseline hosted Mollu job passed
on Ubuntu and macOS at `00bad59`. The earlier HTTP 618 failure
belonged to a different revision. Prune FHE's current starting
`eb1d106` workflow also passed. This batch was verified locally.
[Mollu hosted baseline](https://github.com/RandomAccessMachines/mollu/actions/runs/46729255812) · [Prune hosted baseline](https://github.com/RandomAccessMachines/prune-fhe/actions/runs/46731827700)

- `tools/verify.sh` passed on macOS. It ran the Lean build, Lean
  kernel replay, axiom audit and statement snapshot comparison.
  All 74 prior frozen statements are unchanged. Seven additional
  statements match their frozen batch interfaces. The suite checks
  the independent decision and timing replays, exact public stage
  planner, centered RNS regressions, shared-score arithmetic and
  sparse return fixture. All 18 Python tests and the default CKKS
  Go tests passed.
- `tools/check-independent.sh` passed locally. Nanoda accepted
  the exported closure of 21,625 declarations using the three
  allowed axiom dependencies. This is an audit size.
- `GOMAXPROCS=2 go vet -p=2 ./...` and `go mod verify` passed in
  the CKKS module. Separately, the default CKKS suite passed in
  a local Ubuntu 24.04 ARM64 container using the macOS host's
  cross-built Go test binary. The Lean and nanoda checks were on
  macOS. The opt-in full-ring data were collected on macOS.
- Prune FHE's four opt-in encrypted checkpoint comparisons
  passed on macOS. The pinned weights and tokenizer digests were
  checked and the independent artifact/source audit reproduced the
  held-out conclusions. The complete Prune FHE Go race suite
  (`GOMAXPROCS=2 go test -race -p=2 ./...`) also passed locally
  for the coordinate-study tree at `0459df8`.

[Declaration axioms](batch-014-axioms.json) · [Frozen signatures](../theorem-statements.txt) · [Independent review](batch-014-independent.md)

## CPU reproduction

```sh
tools/verify.sh
tools/check-independent.sh
mkdir -p .check
(cd experiments/ckks && GOMAXPROCS=2 GOOS=linux GOARCH=arm64 CGO_ENABLED=0 \
  go test -p=2 -c -o ../../.check/ckks-batch014-linux-arm64.test .)
docker run --rm --pull=never --cpus 2 --memory 2g -e GOMAXPROCS=2 \
  -v "$PWD/.check/ckks-batch014-linux-arm64.test:/mollu-ckks.test:ro" \
  ubuntu:24.04 /mollu-ckks.test -test.count=1
```

The optional full-ring experiments have isolated application, setup and
timing boundaries. Use the exact Q/P products and source revisions in
their raw data and decision records. Default tests exercise the small
mathematical checks and reproduce saved results rather than rerunning
all timing work.
[Opt-in run commands and scopes](../decisions/batch-014.md)
