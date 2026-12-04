# Batch 268 · Stock ratio-eight polynomial passes a finite screen outside the exposure guide

Twelve of 48 stock `CosDiscrete` profiles passed the finite `5e-4` endpoint screen on both B265 energy layouts. The existing B172 degree-48, three-double-angle, degree-five inverse fit passes this different coefficient envelope at a worst sampled sum of `4.682135e-6`. It is the proposed native diagnostic at EvalMod scale `2^48` with the frozen two-group transforms. Every finite-passing polynomial reserves at least 11 EvalMod limbs. The stocked N16,384 geometries in this batch give neither a finite-passing ordinary exposure below the 430-bit guide nor an encrypted precision claim. [Frozen protocol](268-stock-refresh-screen-spec.md) · [Native coefficient and prime export](../../benchmarks/batch-268-stock-refresh-screen-raw.json) · [Independent arithmetic replay](../../benchmarks/batch-268-stock-refresh-screen-replay.json)

## Scalar and encoding results

The experiment used stock Lattigo plaintext encoding of both prepared and original-model energy vectors at N8,192. It retained the repeated B265 slots, showed zero off-support encoded coefficients, and applied the native B267 multiplier exactly in the Q0 coefficient model. The strict-tag prepared radii were `0.0208151205` for shards and `0.0431589699` for Duet. The independent reduced-size Fourier reference matches each measured encoding within `1.3e-15` in clear units. The normalized endpoint allowance is approximately `1.09375e-4` per coefficient. No ciphertext arrays were created. Before applying the stock polynomial the model places each actual centered value, and its two perturbation endpoints, in each of the 35 sectors. Stage arithmetic, sparse key switching and ring-switch errors remain outside the endpoint score. [B267 native entry evidence](../handoffs/b265-normalization-ingress.md)

| Stock polynomial, angles, inverse | Reserved depth | Maximum full sampled sum | Finite gate |
| --- | ---: | ---: | --- |
| 36, 0, 3 | 8 | `3.891703e17` | Fails |
| 48, 3, 3 | 11 | `1.512673e-4` | Passes |
| 48, 3, 5 | 12 | `4.682135e-6` | Passes |
| 64, 3, 7 | 13 | `1.959875e-7` | Passes |

The shallowest inverse-containing candidate fails already at one admissible sampled coefficient. At the Duet model imaginary mean, carry `−17` and the lower disturbance endpoint, rational evaluation of the exported degree-36, zero-angle fit and its degree-three inverse gives a decoded coefficient error near `9.98007e13`. The exact dyadic enclosure is in the replay. That rules out an all-sector scalar certificate for this profile. It supplies no occurrence probability for that carry. The last three rows have results on the declared finite points. A summed endpoint score supplies no enclosure of unsampled phase intervals. [Pinned stock cosine and inverse](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_parameters.go#L110-L226) · [Han–Ki](https://eprint.iacr.org/2019/688)

## Basis, caps and handoff

The exact Q2–Q7 prefix is `[1099511922689,1099512938497,1099510054913,1099514314753,1099514478593,1099508121601]`, appended to the original B265 Q0/Q1. Every selected prime splits for the N16,384 ring. A late Q1 down-switch keeps the original Q1 residual join available. Output Q7 reserves enough depth to test packed channel separation, a four-level inverse polynomial, and a public weight at a level above Q1. Those later operators still need a native scale and accuracy check. Use the checker in B267 with CtS factor one and StC correction `2^55/(16·ΔE)`.

| `(48,3,5)` at F48 | CtS / EvalMod / StC cap | Total log₂(QP) | Capped key coefficient bytes with ring switches | Physical prepared diagonal coefficient model |
| --- | --- | ---: | ---: | ---: |
| One rescale group per transform | 21 / 20 / 8 | 1097.0000 | 4,100,456,448 | 378,011,648 B |
| Two rescale groups per transform | 23 / 21 / 9 | 1177.0000 | 4,129,292,288 | 271,712,256 B |

The two-group diagonal counts are `[8,15,15,15]` and `[30,15,15,8]` from the symbolic stock factorization. Its 27 distinct Galois entries have caps Q23 for 23 keys, Q21 for one, and Q9 for three. The ledger includes H32 bridge ingress at Q0, bridge return at top Q, separate ring ingress at Q0 and egress at Q1. These are allocation geometry estimates. The experiment issues none of the keys or prepared operands and measures neither their residency nor their preparation cost. [Pinned DFT planning](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go)

The Q1-only degree-36 example at scales 22 and 24 constructs exact QP around 414.05 and 428.97 log₂ bits. Both use the failed depth-eight polynomial and leave no inverse budget. The following also excludes unpriced passing modes from fitting this frozen Q1 geometry. At requested size `b`, the stock alternating generator always returns primes above `2^(b−1)`. This coarse bound avoids relying on a floating comparison near its half-bit cutoff. With at least 11 EvalMod limbs at requested scale at least 20, CtS at 54, StC at 45 and P at 30, the exact product is above `q0·q1·2^335`, itself above `2^442`. This is a bound on the frozen sizing family. The 430-bit benchmark is the ordinary uniform-ternary screen from the current classical category-128 guideline. It leaves the various dense/sparse key relationships, auxiliary bases, and output exposure outside a joint-security conclusion. [Pinned prime generator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/primes.go) · [Primary guide, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

The next informative diagnostic is the actual B265 B energy through capped ring-up, strict R8 and the F48 two-group B172-ratio fit. Record normalization, bridge residue and end-to-end output gates before running C or the P15 join. Any positive measurement requires the actual B and C weighted outputs and the complete key transcript. The geometry result motivates a separate compact parameter or refresh construction if useful normalized execution needs the ordinary guide.

## Reproduction

Freeze `a7d43299c42c3b7c351db57d57c0633be2576629`. The first compile identified an unused import before evaluating profiles. The working source is `21f84517a9c28538bbd8bd896b74abfee6d0247f`. It used Go 1.25.2 with Lattigo v6.2.0 on macOS ARM64 under one CPU lease `dcbf49e8-3715-48ab-9216-e45bd4683cfa`. The executable SHA-256 is `1fbb3bc5e54870def08789b88d1222ac08cd6bc1935549dc412559a4a934d1d6`. Python 3.12.12 rechecked exact prime products, symbolic diagonals, and the rational witness. Its independent floating recurrence reproduced the four selected screen conclusions. [Failed compile preflight](../../benchmarks/batch-268-stock-refresh-screen-preflight.log) · [Native export log](../../benchmarks/batch-268-stock-refresh-screen.log)

```sh
python3.12 -B -m experiments.replay_b268_refresh_screen \
  | cmp - benchmarks/batch-268-stock-refresh-screen-replay.json

export MOLLU_B268_ROOT="$PWD"
export MOLLU_B268_OUT="$(mktemp -d)"
export MOLLU_B268_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B268_FIXTURE="$MOLLU_B268_OUT/fixture.json"
export MOLLU_B268_B170="$PWD/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B268_SPEC="$PWD/research/batches/268-stock-refresh-screen-spec.md"
python3.12 -B tools/research_resources.py run --owner mollu-b268-stock-screen --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 128 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B268_FIXTURE"
    cd "$MOLLU_B268_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B268_OUT/quantized.test"
    MOLLU_B268_SCREEN="$MOLLU_B268_OUT/native.json" "$MOLLU_B268_OUT/quantized.test" \
      -test.run "^TestBatch268RefreshScreen$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b268_refresh_screen \
  --raw "$MOLLU_B268_OUT/native.json" --binary "$MOLLU_B268_OUT/quantized.test"
```
