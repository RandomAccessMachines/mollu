# Batch 061 matched CI-CKKS CPU timing

Freeze after the two untimed accuracy qualifications and before
collecting timings. Reuse the B061 half-packed CI plan and the blocked
complex E′ control on the identical ordered Q7/P52 coefficient basis.
Both execute 32 queries and release 64 real coordinates per query.
There is no exclusive CPU reservation for this batch. Timings are
diagnostic. Use the retained platform, executable and source digests,
and contemporaneous process snapshots to identify the actual attempt.
The snapshots provide two observations of competing work.
[Basis and qualification](061-real-ci-gated-ffn.md)

Run four independent key blocks, with two distinct timed 32-query
requests per block. In each block each arm independently generates a
fresh symmetric key and evaluation bank in its own ring. Match the
original public fixture rows. Encryption randomness remains fresh
and the rings' secret keys are independently sampled. One disjoint
32-row calibration request warms each arm and block using the
fixture's frozen warmup row IDs. Preserve all draws in the receipt.
Each key block uses the next 64 held-out row IDs in fixture order.
Label E′ as A and CI as B. Execute `AB, BA, BA, AB` in block order.
Use one Go worker with `GOMAXPROCS=1` and `GOGC=100`.

The complete span begins before client input packing and ends after
the release coordinates have been extracted from the decoded vector.
Charge encoding, symmetric encryption, native request serialization
and parsing, both linear maps, all activation operations, the
alignment or real extraction, rotations for the reduction, native
reply serialization and parsing, decryption and decoding. Use
one common timed harness for both arms. Report the CI alignment time
as a subset of activation time and the E′ real-extraction time as
a subset of its down stage. Record key generation and evaluator setup,
public diagonal preparation, allocation deltas and process peak
separately. Reference comparisons and CI's trusted stage decryptions
are outside the online measurement. Both arms decode the physical
slot count with the same complex-output API and release the common
2,048-coordinate prefix.

Check finite released coordinates, degree one, level zero,
scale 2^34, NTT and batching metadata, and max own-backend error
`5e-4` in every warmup and timed request. Both arms must meet
the 15% worst-row bound. Check the 5% aggregate model bound in each
warmup and in the complete timed cohort for each arm. Recheck actual
key bytes, prepared diagonal bytes, and request/reply bytes against
the qualification. The attempt records precision or setup failures;
they prevent a successful timing comparison. Stop after the single
frozen campaign. Keep any operational failure visible in its own
attempt record.

Report per-pair differences and ratios using complete time, the
paired median and quartiles, and separate key-block and relative-order
summaries. The independent units are the four key blocks. The practical
latency target for CI is a paired median at least 5% below E′ and a
favorable median in every block. Report the observed precision, wire,
and added key-bank bytes as separate trade-offs. Any result without
the frozen timing target or a useful cost/precision trade-off remains
a comparator result. This is a single FFN and a deployment comparison
across different ring structures, with security matching still open.

## Execute

Build the test binary outside the window and reproduce the qualified
fixture first. This shell command uses the same test parameters as
the retained campaign. For each attempt the generated directory
retains the command output, filtered process snapshots and the raw
receipt. The snapshots include executable basenames for processes
reported at 10% CPU or above. They record their wall-clock time and
are linked to the execution UUID, source, binary and receipt hashes.
[Qualification and fixture](061-real-ci-gated-ffn.md#qualification-and-stopping)

```sh
mkdir -p .check/b061
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b061/quantized-ci-timing.test)
ffn_sources=experiments/quantized
export MOLLU_STORIES_CI_TIMING_SOURCE_SHA256="$(cat \
  "$ffn_sources"/stories_ffn_real_ci_timing_test.go "$ffn_sources"/stories_ffn_real_ci_test.go \
  "$ffn_sources"/stories_ffn_ckks_test.go "$ffn_sources"/stories_ffn_factored_test.go \
  "$ffn_sources"/stories_ffn_blocked_eight_test.go | shasum -a 256 | cut -d' ' -f1)"
export MOLLU_STORIES_CI_EXECUTION_ID="$(uuidgen)"
b061_run=".check/b061/$MOLLU_STORIES_CI_EXECUTION_ID"
mkdir "$b061_run"
b061_test=.check/b061/quantized-ci-timing.test
b061_binary_sha="$(shasum -a 256 "$b061_test" | cut -d' ' -f1)"
b061_snapshot() {
  date -u '+wall_utc=%Y-%m-%dT%H:%M:%SZ'
  LC_ALL=C ps -Ao pcpu=,rss=,ucomm= | awk '$1+0 >= 10 {
    name=$0
    sub(/^[[:space:]]*[^[:space:]]+[[:space:]]+[^[:space:]]+[[:space:]]+/, "", name)
    sub(/^.*\//, "", name)
    print "cpu_percent=" $1, "rss_kib=" $2, "process=" name
  }'
}
{
  printf 'execution_id=%s\nsource_sha256=%s\nexecutable_sha256=%s\n' \
    "$MOLLU_STORIES_CI_EXECUTION_ID" "$MOLLU_STORIES_CI_TIMING_SOURCE_SHA256" "$b061_binary_sha"
  b061_snapshot
} > "$b061_run/preflight.txt"
export MOLLU_STORIES_CI_PREFLIGHT_SHA256="$(shasum -a 256 "$b061_run/preflight.txt" | cut -d' ' -f1)"
b061_exit=0
GOMAXPROCS=1 GOGC=100 MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b054/encrypted-fixture.json" \
  MOLLU_STORIES_CI_TIMING_RECEIPT="$PWD/$b061_run/timing.json" \
  "$b061_test" -test.v -test.run '^TestBatch061StoriesCITiming$' > "$b061_run/command.log" 2>&1 || b061_exit=$?
{
  printf 'execution_id=%s\npreflight_sha256=%s\nexit_code=%s\n' \
    "$MOLLU_STORIES_CI_EXECUTION_ID" "$MOLLU_STORIES_CI_PREFLIGHT_SHA256" "$b061_exit"
  if test -f "$b061_run/timing.json"
  then
    printf 'timing_sha256=%s\n' "$(shasum -a 256 "$b061_run/timing.json" | cut -d' ' -f1)"
  fi
  b061_snapshot
} > "$b061_run/postflight.txt"
cat "$b061_run/command.log"
test "$b061_exit" -eq 0
```

## Observed result

The single campaign ran on an Apple M1 Max with Darwin 27.2.0 ARM64,
Go 1.25.2 and pinned Lattigo v6.2.0. All eight pairs met both accuracy
contracts. CI lost every latency pair. Its median paired ratio against
E′ was 1.067116 and its median absolute time difference was +14.547 ms.
The interval from the first to the third sample quartile was
1.058579–1.073195. The paired range was 1.050647–1.096768.
Independent key-block medians were 1.055373, 1.059359, 1.070834 and
1.086574. E′-first and CI-first medians were 1.068240 and 1.067116.
These are descriptive summaries of eight observations over four keys
in each arm.
[Raw pairs](../../benchmarks/batch-061-stories-ffn-ci-timing-m1max.json) ·
[Replayed comparison](../../benchmarks/batch-061-stories-ffn-ci-comparison.json)

| Metric | Standard blocked complex E′ | CI late alignment |
| --- | ---: | ---: |
| Complete median | 216.902 ms | 231.298 ms |
| Online median | 211.329 ms | 225.408 ms |
| Affine median | 124.769 ms | 132.377 ms |
| Activation median | 36.563 ms | 43.416 ms |
| Alignment within activation | 0 ms | 4.336 ms |
| Down map and reduction median | 50.092 ms | 49.598 ms |
| Real extraction within down span | 2.606 ms | 0 ms |
| Held-out aggregate error | 0.697635% | 0.638740% |
| Held-out worst row error | 7.157988% | 6.633325% |
| Maximum backend correspondence error | 1.39141e-4 | 1.04635e-4 |
| Maximum difference to the real gate | 5.48168e-3 | 1.04635e-4 |
| Serialized key bank | 246,437,750 B | 248,010,758 B |
| Prepared diagonals | 117,047,296 B | 117,047,296 B |
| Native request plus reply | 2,097,884 B | 2,097,884 B |

The larger CI affine and activation spans account for most of the
observed difference. The rotation and extraction entries are subsets
and should be counted once. The median total allocations were
38,900,664 B for E′ and 39,006,936 B for CI. The timed samples recorded
zero and two GC cycles, respectively. The process high-water RSS
through both arms was 1,113,522,176 B. The preflight snapshot observed
a Codex process at 23.5% CPU, and the postflight snapshot contained no
process at the reporting threshold. The corpus retains this campaign
as diagnostic.
[Bound process snapshots](../../benchmarks/batch-061-stories-ffn-ci-process-snapshots.json)

Each measured bank includes an unused identity Galois key at cap
six. Independent review computes its serialized size as 14,681,336
bytes in either bank. Removing it symmetrically would preserve the
recorded bank-size difference. The current byte totals describe the
executed banks and do not establish minimum residency.
[Independent measurement review](../reviews/batch-061-independent.md)

Retain CI as a real-ring comparator. It more closely reproduces the
real gate and modestly improves the held-out model error. It uses more
key bytes and whole-workload time on the observed CPU comparison,
missing the frozen latency target. The tested CI packing supplies no
cost advantage over E′ for this contract.

The replay checks the raw execution identity and snapshot digests,
workload pairing, ordered moduli, key and wire bytes, timing boundaries
and output gates. Its optional arguments verify the retained executable
and fixture. The qualification source bundle excludes the new timing
adapter and keeps its archived digest.

```sh
python3 -m experiments.stories_ffn_ci_replay --check-current-sources \
  --fixture .check/b054/encrypted-fixture.json --binary .check/b061/quantized-ci-timing.test \
  | diff -u benchmarks/batch-061-stories-ffn-ci-comparison.json -
```
