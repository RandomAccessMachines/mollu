# B309 · One retained limb makes the live BGV square exact on the tested workload

The retained-limb BGV path passed all four fresh draws. It preserved
every hidden value and original score and recovered all 16,384
additional field and trusted-integer squares exactly. The arbitrary
precision replay matched all 16,384 centered square coefficients with
zero physical wraps. The actual request and two replies used
**11,431,008 bytes** with an empty evaluation-key bank.
[Frozen spec](309-retained-bgv-square-spec.md) ·
[Native receipt](../../benchmarks/batch-309-retained-bgv-square-raw.json) ·
[Exact wide replay](../../benchmarks/batch-309-retained-bgv-square-replay.json)

## What the retained limb changes

The B307 phase failure followed ciphertext-modulus reduction after
the product, despite every incoming field contrast matching. B309
keeps the N4096 standard ring, T = 147457, the same B301 input
corpus and two original rounded drops. It inserts the 48-bit
`194723964682241` after Q0 in the original ordered Q chain.
The target width was frozen from the largest B307 exact product
coefficient. A centered radius at least eight times that peak gives
an integer lower prime threshold of 194723964273271. The replay
independently finds the first prime congruent to 1 modulo 16384
meeting that threshold. This selects the declared width from the
previous public diagnostic. Fresh native phase headroom is observed
separately below.
[B307 captured wrap failure](307-masked-score-square.md) ·
[Executable prime and phase reconstruction](../../experiments/replay_b309_retained_bgv.py)

| Ciphertext boundary | Active level | Degree | Field scale |
|---|---:|---:|---:|
| Dense input | 3 | 1 | 1 |
| Hidden after the first drop | 2 | 2 | 17931 |
| Ten live heads after the second drop | 1 | 4 | 118303 |
| Ten copied Q0 projected heads | 0 | 4 | 118303 |
| Restored live contrast | 1 | 4 | 118303 |
| Square | 1 | 8 | 13568 |

The server runs the original two layers once. Their dropped primes
remain 33292289 followed by 33538049. The ten original replies
use copies restricted to their Q0 words and retain their original
field scale. The native checks compared 819,200 projected coefficients
and the original metadata, then checked both live and delivered
scores exactly. The frame uses the original B306 descriptor. A
wide path separately restores the public joint center difference at
the actual score tag in both retained limbs. The keyless square uses
the existing symmetric tensor and preserves the two-limb result
through its own exact tight frame. Its field coordinates and the
canonical root recovery were checked after reopening that frame.
[Native projection and frame checks](../../experiments/quantized/two_stage_b309_retained_bgv_test.go) ·
[Shared keyless tensor](../../experiments/quantized/two_stage_keyless_square_test.go)

## Native physical phase

The exact retained product is 219239693692571385072365486081.
The component tensor audit checked 294,912 ordinary NTT coordinates
across the four draws. Centered T-scaled diagnostic phases use
decimal strings so the replay preserves arbitrary-precision words.
After the integer negacyclic square, every observed centered phase
word equals the unreduced coefficient. The quotient in the retained
product modulus is zero at each coordinate, so the wrap effect in
the plaintext field vanishes. The distinct masked realizations all
passed without retuning.

| Draw | Maximum absolute pre-square coefficient | Maximum absolute unreduced square coefficient | Centered radius divided by peak | Wrong field or trusted integer slots |
|---|---:|---:|---:|---:|
| 0 | 7,098,373,214,379 | 6.420674e27 | 17.073 | 0 |
| 1 | 11,271,791,064,397 | 1.178636e28 | 9.301 | 0 |
| 2 | 7,448,969,154,023 | 5.504486e27 | 19.915 | 0 |
| 3 | 8,977,272,549,500 | 1.261107e28 | 8.692 | 0 |

The archived phases are trusted test observations under discarded
client keys on the fixed public inputs. They are separate from
the evaluator algorithm and contain no ciphertext components or
key words. Passing this workload leaves a uniform bound on masked
phase headroom open. The live ciphertext supplies the field square.
Exact ordinary integer recovery is a trusted final decode for the
corpus's bounded contrast. A subsequent encrypted wide-integer
consumer would require an additional representation contract.
[Canonical margin aperture and trusted decoder](307-score-contrast-scout.md) ·
[Centered decode invariant](../../Mollu/BGVDecode.lean)

## Actual bytes

| Frame | B306 predecessor only | B309 with live square | Difference |
|---|---:|---:|---:|
| 64 column request | 6,553,632 | 9,699,360 | +3,145,728 |
| Ten original Q0 replies | 1,280,032 | 1,280,032 | 0 |
| Separate degree-eight square | — | 451,616 | +451,616 |
| Total | 7,833,664 | **11,431,008** | **+3,597,344** |

Both B309 output frames were serialized and reopened in process.
The extra 48-bit limb is paid on the input and in the first two
encrypted layers. Against the predecessor-only B306 packet the
larger contract adds 45.92% in actual encoded bytes. A user who
already receives all ten scores can compute a terminal square
locally at the predecessor's byte price. B309 supplies an encrypted
field output before trusted release. Timing, peak memory, matched
security and a same-output comparison with encrypted CI remain
separate obligations.
[Actual bytes and shape checks](../../benchmarks/batch-309-retained-bgv-square-raw.json)

## Reproduction

Native correctness ran once on macOS arm64, Go 1.25.2, Lattigo 6.2.0,
lease `b0225fa8-308a-4280-9de6-2416f016c170`. Compiled revision
`6da556d688994e7309ad1fbebf4fce0c7e7d69d3`.
Binary SHA-256
`3db15878bc0866ea05f56b0a7554487bd9f5e346049009bd76618980aa48f3e2`.
Raw SHA-256
`54f18d1d1deb927eb7d37bfd38fb876ac7e045ba673ab4a79b20e7b18019d50f`.
The archive replay checks the native packet lengths and every
phase and slot digest. The B307 historical replay also still passes.
[Execution log](../../benchmarks/batch-309-retained-bgv-square.log)

```sh
output="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b309-retained-bgv \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 120 --wait-seconds 25 -- \
  env GOENV=off GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB \
  MOLLU_B309_SOURCE="$(git rev-parse HEAD)" MOLLU_B309_RECEIPT="$output/native.json" \
  sh -eu -c 'cd experiments/quantized && go test -mod=readonly -p=1 -c -o "$1" . &&
    "$1" -test.run="^TestBatch309RetainedBGVSquare$" -test.count=1 -test.v' sh "$output/quantized.test"
python3.12 -B -S -m experiments.replay_b309_retained_bgv --verify
```

Use the replay's `--raw` and optional `--binary` for fresh
receipt checking under new entropy. The archived result measures
correctness and bytes at the common classifier cut.
