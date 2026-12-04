# Batch 273 · Public diagonal rounding reproduces the B268 CtS failure

On both saved B268 lifts, the actual stock rounded public diagonals reproduce the native CtS readout to within `1.15e-6`. The corresponding unrounded maps agree with the trusted lifted coefficients within `2.44e-12`. This accounts for the observed discrepancies of 0.08928 and 0.09506 in normalized coefficient units. Both higher-precision alternatives improve that coefficient error by more than tenfold. Their ideal continuations still miss the `5e-4` complex energy gate. Close these priced repair profiles. [Frozen discriminator](273-public-cts-diagonals-spec.md) · [Raw public replay](../../benchmarks/batch-273-public-cts-raw.json) · [B268 independent diagnosis](../reviews/batch-268-independent.md)

## Paired results

| CtS public factors and rescale grouping | Plaintext log₂ scales | Public-to-lift coefficient error B / C | Energy error after ideal periodic reduction and StC B / C |
| --- | --- | --- | --- |
| Three, `[3]` | 20 / 20 / 20 | 0.0892811 / 0.0950586 | 29.39848 / 30.33579 |
| Two, `[2]` | 30 / 30 | 0.00202469 / 0.00171118 | 0.512617 / 0.461356 |
| Three, `[1,2]` | 60 / 24 / 24 | 0.00570357 / 0.00510804 | 1.75729 / 1.62665 |

The native archived CtS produces ideal continuation errors `29.39849 / 30.33581` on the same inputs. The stock rounded public replay agrees with its normalized complex entries within `1.141515e-6 / 9.894015e-7`. Both alternative unrounded maps preserve the exact bit-reversed signal up to binary64 error. The two-factor arm cuts the maximum coefficient discrepancy by about 44× and 56×. The smallest residual energy error still exceeds the gate more than 900-fold. Spending one high-precision factor early leaves two approximate factors with about 24-bit scales in the two-rescale arm. Its measured error is larger than the one-rescale two-factor profile.

## Public computation and cost scope

The worker reconstructs the physical CKKS slots of the saved lift using the stock encoder's special FFT. It includes the measured odd coefficients. `GenMatrices` supplies the initialized public `RepackImagAsReal` maps. Each rounded case uses the stock diagonal encoding with the original BSGS pre-rotation and (q^{1/d}) plaintext scale for a group of (d) factors. Each decoded diagonal uses the actual Q0 limb after removing Montgomery representation and undoing its giant pre-rotation. The maximum ideal slot magnitude times the scale plus one stays below `q0/2` for every operand, so the rounded coefficient representation fits the centered limb. Both the unrounded and rounded cases apply the resulting diagonal maps in complex slots and independently account for real/imaginary repacking and the normalization `Kq0/F`. The native-sized public coefficient arrays are allocated, but no ciphertext or secret/evaluation key is generated. [Pinned matrix construction](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go#L159) · [Pinned plaintext-diagonal encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go#L205)

| Grouping | Public diagonals | Total prepared array bytes | Distinct isolated CtS and Trace Galois elements | Modeled BSGS switches across factors |
| --- | ---: | ---: | ---: | ---: |
| `[3]` | 78 | 245,366,784 | 28 | 26 |
| `[2]` | 191 | 600,834,048 | 38 | 36 |
| `[1,2]` | 78 | 245,366,784 | 28 | 26 |

The distinct counts include conjugation and the rotation shared by sparse repacking and Trace. The switch column excludes those operations. The arrays are summed across factors. With the other B268 consumers and stock top-cap provisioning held fixed, the two-factor union rises from 34 to 45 Galois elements and from 4,461,166,592 B to 5,931,794,432 B modeled expanded key coefficient payload. These are geometry and issued-public-array sizes. Runtime, peak memory and security require separate evidence. The `[1,2]` profile consumes a second prime before EvalMod. Keeping the nonlinear and output contracts needs a new downstream level check. [B268 native diagnostic](../batches/268-live-energy-refresh-spec.md)

The result isolates the dominant observed discrepancy to encoding the public matrices for this instance. It leaves the smaller encrypted arithmetic discrepancy and general precision of other inputs unresolved. Test the shorter periodic functional map from B271 using the same public-rounding discriminator and an actual traced lift. Its logical coefficient count and required transforms differ from B268. A successful phase check alone does not qualify the periodic function or the final encrypted join. [B271 paid ingress](271-paid-scale-rms.md)

## Reproduction

The freeze is `70120aeab509f2176d4ff6ff241408e9d394e09b`. The first compile exposed a type mismatch between the stock CKKS and common diagonal wrappers. No experiment ran in that attempt. The executed source is `81d2ba9e552ca2cff60f9e8f574eaa378eebb54a`, Go 1.25.2, Lattigo v6.2.0 and macOS arm64. One local verification CPU was reserved under `301dd33b-96bf-4454-9cf2-996e31512ccf`. The executable SHA-256 is `33f82de2da4112eb68648b6266ce4afff6059fb8e1d982a43054a3fd35ac465b`. [Compile preflight](../../benchmarks/batch-273-public-cts-preflight.log) · [Public-only correctness log](../../benchmarks/batch-273-public-cts.log)

```sh
root="$PWD"
out=$(mktemp -d "$root/.check/b273.XXXXXXXX")
export MOLLU_B273_B268="$root/benchmarks/batch-268-live-attribution-raw.json"
export MOLLU_B273_RESULT="$out/receipt.json"
export MOLLU_B273_OUT="$out"
export MOLLU_B273_SOURCE="$(git rev-parse HEAD)"
python3.12 -B tools/research_resources.py run --owner mollu-b273-cts --kind verification \
  --cpu 1 --ram-mib 4608 --scratch-mib 128 --wait-seconds 40 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB sh -eu -c '
    cd experiments/quantized
    go test -mod=readonly -p=1 -c -o "$MOLLU_B273_OUT/quantized.test"
    "$MOLLU_B273_OUT/quantized.test" -test.run "^TestBatch273PublicCts$" -test.count=1 -test.v
  '
```
