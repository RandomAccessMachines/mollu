# Batch 303 · Qualified dense CI-CKKS control at the same modulus

The largest public-headroom-admitted input multiplier was **96**.
Both fresh CI-CKKS clients passed the complex 0.25 hidden and score
gates on all 4,096 rows, with no wrong rounded score. This qualifies
an equal-occupancy control for the exact BGV pipeline from B302.
The only intervention was the CI input scale. Its previous multiplier
83 failed the synthetic score gate on both draws.
[Frozen screen](303-ci-scale-spec.md) · [B302 native results](302-dense-native.md) ·
[Raw observations](../../benchmarks/batch-303-ci-scale-raw.json)

## Public selection and native results

The scale screen uses a distinct 4,096-row SHA-256 generator with
domain `mollu/b303/public-calibration/v1`. It encodes the original
centered clear scores at the proposed final scale on all three Q
limbs, inverse-transforms and reconstructs the centered integer
coefficients. Retaining full Q exposes candidate encodings that would
already be out of range at the final Q0. The screen requires the
maximum magnitude to be at most `3*Q0/8` across all ten score
polynomials. The archived extrema occur at coefficient zero in output
columns 9 and 7. The replay recomputes these two witnesses from the
model score means and the encoder's binary64 scale.

| Multiplier of 2²² | Maximum centered calibration coefficient | Admitted |
| ---: | ---: | --- |
| 96 | 65,719,952,813,667,160 | Yes |
| 112 | 121,754,326,161,739,856 | No |
| 128 | 207,707,505,188,873,952 | No |
| 144 | 332,707,261,119,190,016 | No |
| 160 | 507,098,401,340,024,384 | No |
| 166 | 587,549,773,178,264,320 | No |

The input scale is `0x1.8p+28`. The two realized output scales are
`0x1.202403f06c0b893b219f9661fc745d8ep+32` and
`0x1.48cfe2f6ced5db3845f96daa66e5c88cp+41`. The replay derives these
bits with exact rational arithmetic and the pinned 128-bit
round-to-nearest-even scale operations. The arithmetic, layer levels,
and keyless N4096 conjugate-invariant basis from B302 are unchanged.

| Fresh draw | Maximum hidden complex error | Maximum score complex error | Closest signed reply coefficient to midpoint, remaining distance |
| ---: | ---: | ---: | ---: |
| 0 | 0.0007167163 | 0.2155727256 | 78,495,650,160,626,072 |
| 1 | 0.0008851870 | 0.2305182993 | 78,495,650,760,015,598 |

Each draw checks all 40,960 hidden values and 40,960 released scores.
It combines 1,536 archived rows and 2,560 synthetic rows from B301.
Both packet opens preserve all serialized coefficients, metadata
values and independent coefficient backing arrays. The descriptors
reuse immutable public scale metadata within the same process. The
request is 6,946,848 B and the reply is 1,484,832 B. The qualified
CI frame total is **8,431,680 B**. The separate B302 BGV draws use
**7,833,664 B**, 598,016 B or 7.09% smaller with this codec. Both
expose empty evaluation-key banks. These are physical frame sizes on
the named chains. No latency, uniform decrypted precision, long-model
throughput or matched-security claim follows. Continued calibration of
uniform headroom requires a domain beyond the sampled scores.

## Reproduction

Compile `deea1a4295b1c7a0cf5db3b710e525898fe67ebd` from a clean
worktree. The archived run used macOS ARM64, Go 1.25.2, Lattigo
v6.2.0, one cooperative CPU slot and a 2,200 MiB RAM declaration.
Fresh cryptographic draws produce new packet hashes and error values.

```sh
mkdir -p .check/b303-repro
git rev-parse HEAD > .check/b303-repro/source
python3.12 -B tools/research_resources.py run --owner b303-ci --kind experiment \
  --cpu 1 --ram-mib 2200 --scratch-mib 120 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    run="$PWD/.check/b303-repro"
    go -C experiments/quantized test -mod=readonly -c -p=1 -o "$run/quantized.test" .
    cd experiments/quantized
    MOLLU_B303_SOURCE="$(cat "$run/source")" MOLLU_B303_RECEIPT="$run/native.json" \
      "$run/quantized.test" -test.run "^TestBatch303CIScale$" -test.count=1 -test.v
  '
```

The [replay](../../experiments/replay_b303_ci_scale.py) checks the
existing receipt on an integration revision without a native rerun.
Run `python3.12 -B -S -m experiments.replay_b303_ci_scale --verify`.
The next gate measures the paired complete transaction, including
each fresh client's work, with the selected CI scale fixed.
[Raw log](../../benchmarks/batch-303-ci-scale.log) ·
[Archived replay](../../benchmarks/batch-303-ci-scale-replay.json)
