# Batch 316 · A wider retained limb qualifies the masked N8192 BGV square

The wider retained prime repairs the square that failed in B315. All four
fresh masked draws pass the unchanged integer release gate on both physical
rows. The complete packet uses 23,563,360 B, an increase of 701,440 B over
the rejected B315 width. The experiment qualifies this tested standard BGV
profile for a later comparison of the same classifier and live square.
[Frozen contract](316-bgv-sized-keep-spec.md) · [B315 disposition](315-bgv-ring-lift.md) ·
[Native phase receipt](../../benchmarks/batch-316-bgv-sized-keep-raw.json.gz) ·
[Exact replay](../../benchmarks/batch-316-bgv-sized-keep-replay.json)

The ordered input Q is `[1125899906826241, 4773235761119233, 33538049,
33292289]`, and its first two primes are the live square basis. The standard
ring at N8192 retains root order 16384, T = 147457 and the same full-degree
two-row packing of 4,096 useful queries. Both division primes and field tags
118303 and 13568 remain unchanged. Each run uses one fresh secret and 64
symmetric input ciphertexts. The ten original degree-four scores are
projected to Q0, and the degree-eight square remains live at Q1 before
trusted field and integer release. P and the evaluation-key bank are empty.

| Draw | Peak unreduced T-phase square coefficient | Wrapped coefficients | Incorrect field or integer slots |
| --- | ---: | ---: | ---: |
| B303 synthetic | 498260716241315442678603971433 | 0 | 0 / 8192 each |
| B301 mixed 0 | 192618522639748566957373223300 | 0 | 0 / 8192 each |
| B301 mixed 1 | 890844296573016321246508415100 | 0 | 0 / 8192 each |
| B316 disjoint synthetic | 397406972548047505485547837842 | 0 | 0 / 8192 each |

The B315 sizing replay selects the first compatible prime whose retained
radius covers eight times the previous sampled peak. B316 independently
reconstructs the frozen synthetic rows from `mollu/b316/fresh/v1` and checks
all 4,096 are distinct from the other panels. The official replay reduces
the signed negacyclic square of each archived pre-tensor T-phase modulo
Q0·keep, compares every coefficient to the returned phase and decodes both
phases in the native BGV row order. Its field and canonical-root output
hashes match the native digests. The archived native counters also report
zero hidden and original-score errors. The new maximum is about one third
of the retained radius `2687092849351912988997507096576`. The eightfold
factor referred to the earlier samples. Uniform precision and a bound for
new encryption draws remain open.

| Tight frame | B315 | B316 |
| --- | ---: | ---: |
| 64-ciphertext request | 19,398,688 B | 20,054,048 B |
| Ten original scores | 2,560,032 B | 2,560,032 B |
| Degree-eight square | 903,200 B | 949,280 B |
| Total | 22,861,920 B | 23,563,360 B |

The physical packet lengths exactly match the earlier width forecast.
The full request exposes about 152.072 bits of Q at N8192. Latency,
actual network transport and matched security remain open. The
next comparison needs a qualified same-contract larger-ring CI control
and explicit native exposure accounting before timing.

## Reproduction

The archived execution used source `81231e49275939071ea69c722acbc89c0ec3e3c1`,
Go 1.25.2 and Darwin arm64, with GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=3000MiB. Its uncompressed raw SHA-256 is
`d4faecd95d5fcf84bf6e313e720681cfd2205e0d0860b798f361b83b29ff5989`.
The binary SHA-256 is
`9d9997e420309d8aff39884cd444bfb982ce5ef84374aacbc3f1512adbc83bb5`.
The public fresh fixture SHA-256 is
`b217773e5e2648a01aa395d1e7c286222c23fc7c0d9586bcf4d37411750c853d`.
The Python replay can also check the original binary with `--binary`.
The B315 and B305 archive verifiers passed with the shared replay helpers.

```sh
python3.12 -B -S -m experiments.replay_b316_bgv_sized_keep --verify
```

To run a new native correctness qualification, use an isolated checkout at
the compiled revision. The public fixtures are deterministic. Each masked
request uses fresh entropy when rerun.

```sh
check=$(mktemp -d "$PWD/.check/b316.XXXXXX")
revision=$(git rev-parse HEAD)
test "$revision" = 81231e49275939071ea69c722acbc89c0ec3e3c1
python3.12 -B tools/research_resources.py run --owner b316-sized-keep \
  --kind verification --cpu 1 --ram-mib 3400 --scratch-path "$check" -- \
  bash -euo pipefail -c 'go -C experiments/quantized test -mod=readonly -c -p=1 -o "$1/quantized.test" .
cd experiments/quantized
env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB MOLLU_B316_SOURCE="$2" MOLLU_B316_OUT="$1/native.json" \
  "$1/quantized.test" -test.v -test.count=1 -test.run "^TestBatch316BGVSizedKeep$"' bash "$check" "$revision"
```
