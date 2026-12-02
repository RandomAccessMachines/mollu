# Batches 033–034 smaller storage, slower CPU projection

Batch 033 completed all 32 paired observations on four fresh
key blocks. Every BGV lane decoded exactly and every CKKS
output met the 0.25 rounding gate. Prepared online spans
covered weights, tag selection, products, rotations, rescales,
and output production. Correctness and serialization ran
outside the spans. [Frozen comparison](../batches/033-parity-cpu-comparison.md)

| Path | Median diagnostic online time | Key bytes | Input bytes | Output bytes |
| --- | ---: | ---: | ---: | ---: |
| One-rescale CKKS | 20.720 ms | 8,390,446 | 918,220 | 393,566 |
| Three-drop packed BGV/BFV | 26.963 ms | 7,866,134 | 524,654 | 131,390 |

The paired latency ratio was 1.3001. The four block medians
were 1.3021, 1.3031, 1.3047, and 1.2958. The wire total fell
from 9,702,232 to 8,522,178 bytes, about 12.16%. The pilot
passed the wire screen and failed the latency screen. The
cooperative Herdr reservation held, and three process
snapshots detected competing activity. These times are
diagnostic. Neither peak heap nor general model speed follows
from this comparison. [CPU receipt](../../benchmarks/batch-033-parity-cpu-macos-arm64.json) ·
[Observer](../../benchmarks/batch-033-host-observer-macos-arm64.json) ·
[Exact summary](../../benchmarks/batch-033-parity-comparison.json)

Batch 034 then tested standard BGV tensoring with the same
limb budget. Each retired prime was one modulo 16384 and two
modulo 65537. Every metadata transition returned to scale one,
as predicted. The first reduction passed in all four fresh
draws. All four lost exactness at the second reduction despite
the correct scale. This rejects the all-standard schedule at
the realized chain. It does not isolate a particular noise term
or exclude a mixed schedule. [Frozen prime search](../batches/034-congruent-drop-primes.md) ·
[Primes](../../benchmarks/batch-034-parity-prime-plan.json) ·
[Failures](../../benchmarks/batch-034-congruent-drops-macos-arm64.txt)

```sh
python3 -m experiments.parity_cpu_compare | diff - benchmarks/batch-033-parity-comparison.json
python3 -m experiments.parity_prime_plan | diff - benchmarks/batch-034-parity-prime-plan.json
mkdir -p .check
(cd experiments/ckks && GOGC=100 GOMAXPROCS=1 \
  MOLLU_PARITY_CPU_RECEIPT="$PWD/../../.check/new-parity-cpu.json" \
  go test -p=1 -count=1 -v -run '^TestBatch033ParityCPUComparison$')
(cd experiments/ckks && MOLLU_BGV_SELECTOR_DIAGNOSTICS=1 GOMAXPROCS=2 go test -p=2 -count=4 -v \
  -run '^TestBatch034CongruentDrops$')
```

The first two commands replay frozen records. The third makes
a new local pilot, for which a fresh coordination and activity
record is necessary. The fourth reenacts the rejected schedule.
The comparison is a single terminal layer with supplied
encrypted parity. Joint key-dependent security and the cost of
admitting inputs or regenerating tags for a later layer remain open.

Independent replay matched the recorded order, all 32 checked
pairs, the reservation interval, and six source hashes. The BGV
arm admits a single already row-packed ciphertext and returns a
duplicate level-zero word. The CKKS arm admits two ciphertexts
and returns an approximate level-two value under the same terminal
rounding contract. The pilot excludes upstream tag creation and
downstream conversion for both arms.
