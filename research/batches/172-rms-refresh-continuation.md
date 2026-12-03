# Batch 172 · Correct period at the B171 refresh boundary

The public CtS and StC corrections restored the intended
normalized coordinate and output units at the actual B171 Q0.
The selected native profile reached Q6 and scale `2^34`, and
met the occupied model-component threshold in both sampled
inputs. Its guard and added-error gates failed. It does not
qualify as a producer for the next encrypted MLP. The pilot
used fresh encryptions of the fixed public RMS vectors with
the actual layout and RNS boundary. It provides isolated
correctness evidence and leaves live B171 chaining open.
[Frozen protocol](172-refresh-continuation-spec.md) ·
[Native failure](../../benchmarks/batch-172-rms-refresh-native-failure.json)

## What changed

At Q0 `87961108481` and scale `2^34`, stock ratio 256 fails
ScaleDown on the actual native path. Ratio 8 admits multiplier
one and exact integer ModUp scale factor eight at EvalMod
scale `2^40`. Its unmodified CtS phase has period 1/2;
odd carries land at a half turn. Multiplying the public CtS
matrix scaling by 2 changes the raw coordinate to the centered
phase divided by exact Q0. The actual coefficient fit includes
the factor `Q0/2^36`, so a public StC factor 1/2 returns the
values to their original units. The charges for both factors
are included in the prepared native transforms. The full
normalized CtS radius was about 0.00217133 in warmup and
0.00177647 in the occupied packet, with observed integer
part at most seven and more than 8,000 odd carries in each.
[Exact scale and receipt replay](../../benchmarks/batch-172-rms-refresh-replay.json)

On the exact clear encoded fixture, the degree-48 CosDiscrete
screen with two double angles failed for both tested inverse
degrees, with conservative summed numerical slot-error
estimates around 0.1503. Three double angles and the degree-five
inverse gave estimates around `2.10e-10` before encryption.
The executed EvalMod stage then differed from the exported
polynomial evaluated on its actual decrypted CtS inputs by
up to `7.13e-6` in complex, coefficient-oriented units.
This locates a native discrepancy after the valid domain
check. Complete per-stage attribution through the final
FFT requires another diagnostic with the evaluated channel
vectors. The scalar screen is finite and uses binary64
polynomial evaluation.
[Scalar screen](../../benchmarks/batch-172-rms-refresh-screen.json)

| Native gate | Warmup | Packet | Threshold |
| --- | ---: | ---: | ---: |
| Maximum added complex error | 0.00101420 | 0.00116608 | 0.001 |
| Maximum occupied model component error | 0.00093542 | 0.00105855 | 0.002 |
| Maximum unused-slot magnitude | 0.00101419 | 0.00116609 | 0.0005 |

Neither sample passed the combined output gate. The optional
six-level budget exercise was skipped because its input gate
failed. The metadata alone records six residual levels.
[Native failure](../../benchmarks/batch-172-rms-refresh-native-failure.json)

## Deployment price and next discriminating check

The N=16,384 bank allocated one P0, 31 Galois keys at provisioned
stage caps, both bridge directions, and one relinearization key.
Its actual serialization was 5,548,394,901 B. The worker's
high-water RSS was 8,074,870,784 B through the experiment.
Prepared CtS and StC coefficient payloads were 320,339,968 B and
135,528,448 B. Native diagnostic packet CPU was about 6.143 s,
including the Q0 copy and native refresh, after 10.784 s of key
issuance and 2.148 s of DFT preparation. Hashing and trusted
decryption are outside the online span. These are single-worker
diagnostics. The predicted additional refresh bank at N=32,768
was 12,459,180,032 coefficient bytes for full packing and
11,782,848,512 B for a separate sparse layout. The latter would
need an executable layout contract. Neither model includes
the preceding B171 bank or the MLP bank. Even before those costs,
refreshing with this profile is a poor replacement for carrying
the levels. The exact maximum QP is about 1,006.36 bits. The
related-key security assumptions remain unresolved.
[Native and modeled prices](../../benchmarks/batch-172-rms-refresh-native-failure.json)

The next narrow hypothesis keeps the actual Q0 coefficients
and reinterprets the input scale as `2^28`. That makes ratio
256 admissible. The ModUp normalization yields period one with
the stock CtS factor, and the original data units are recovered
by the StC factor 1/64. The narrower discrete fitting interval
can be considered because the frozen public RMS coefficients
are inside radius 1/256. For the two public fixtures, an
incoming all-slot fitted and guard bound of `5e-4` gives a
coefficient disturbance at most `(2^34/Q0)*5e-4` before
bridge error, and still leaves an interior margin. This is a
conditional fixture result. It does not cover arbitrary token
tilings or certify the bridge noise. An inverse-free seed with
a higher native EvalMod scale is a separate experiment. The
original failed profile remains preserved.

The pinned methods follow Han and Ki's discrete approximation
and sparse-secret encapsulation. This is a parameter and boundary
correction, with no new cryptographic construction claim.
[Han and Ki](https://eprint.iacr.org/2019/688) ·
[Sparse-secret encapsulation](https://eprint.iacr.org/2022/024) ·
[Pinned evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go)

## Reproduction

```sh
python3 -B -m experiments.replay_rms_refresh_continuation \
  | diff - benchmarks/batch-172-rms-refresh-replay.json
lab="$PWD"
out="$(mktemp -d "$lab/.check/b172-repeat.XXXXXXXX")"
cd "$lab/experiments/quantized"
python3 "$lab/tools/research_resources.py" run --owner b172-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go test -p=2 -c -o "$out/quantized.test"
MOLLU_B172_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json" \
MOLLU_B172_MODE=screen MOLLU_B172_RECEIPT="$out/screen.json" \
  env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  "$out/quantized.test" -test.run '^TestBatch172RMSRefreshContinuation$' -test.v -test.count=1
```

Use mode `native`, an unused receipt path and
`GOMEMLIMIT=12000MiB` inside a coordinated 24 GiB resource lease
to execute the native path. The first native run exited nonzero
after writing its failed output gate. It ran on macOS ARM64 with
Go 1.25.2 and Lattigo v6.2.0. The raw receipt SHA-256 was
`50c78850ddc053c4cf78f1ea7f6370deb38fc41fd048ab29d56cf22d9665272b`.
