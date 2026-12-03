# Batch 238 · Three tight replies qualify for the trained real CKKS control

The direct four-column projection passed **all eight paired cohorts** under two fresh CI keys. The largest complex score error was **0.2240421** under the unchanged **0.25** gate, with every score rounding correctly. Tight reply bytes fell from **1,484,832 to 445,472** at the same 6,946,848-byte request. Use this sampled CI reply as a control in the next complete CPU comparison. [Frozen protocol](238-ci-quarter-reply-spec.md) · [Raw observations](../../benchmarks/batch-238-ci-quarter-reply-raw.json)

## Why four columns

Within each reply group, the server multiplies the final degree-four ciphertexts by the real basis elements `c_0,c_1,c_2,c_3` and adds them at the same one-prime prefix. For a noiseless 512-wide message embedded at multiples of eight, multiplying by a positive factor `c_r` puts the desired column in residue `r` and its reflected terms in residue `8−r`. The occupied lanes 0–3 avoid these reflections in 5–7. The recipient decrypts the full reply, gathers coefficients `8k+r` and decodes the resulting degree-512 real plaintext. This removes the backward recursion that failed all eight B236 CI cohorts, whose worst packed score error was 17.70772. Real exchanged ciphertexts still contribute error through off-coset coefficients. [B236 receipt](../../benchmarks/batch-236-keyless-packed-reply-raw.json)

The exact test unfolded each CI input into a full signed negacyclic polynomial and multiplied by the public basis terms using coefficient arithmetic. All **10,400** transparent comparisons passed, including off-coset words and degree boundaries. The same independent arithmetic matched all **98,304** coefficients of the opened native packed phases against the assembled original phases. On those same ciphertexts the largest difference between releases was 0.2120631 complex score units. These are observations under the declared fixture and two independent keys. [Go qualification](../../experiments/quantized/two_stage_ci_quarter_reply_test.go) · [Deterministic replay](../../benchmarks/batch-238-ci-quarter-reply-replay.json)

| Same CI ciphertexts per paired cohort | Original tight | Four-column tight |
|---|---:|---:|
| Reply ciphertexts | 10 | 3 |
| Reply bytes | 1,484,832 | 445,472 |
| Complete request and reply bytes | 8,431,680 | 7,392,320 |
| Worst absolute complex score error | 0.1491201 | 0.2240421 |
| Wrong rounded scores out of 40,960 | 0 | 0 |
| Evaluation bank bytes | 0 | 0 |

The complete wire saving is 1,039,360 B, about 12.33%. The original images, trained weights, native two-stage evaluation, ring dimension, moduli and output scale are shared within each pair. The terminal changes preserve phase linearity and the declared occupied score positions in the ideal representation. Kim and Song give the CI algebra used here. HERMES provides a nearby control for key-mediated packing, with a different boundary. The result is a workload-specific codec qualification. [CI-CKKS](https://eprint.iacr.org/2018/952) · [HERMES](https://opencryptology.org/2023/1244)

The run took an ordinary CPU lease on macOS ARM64 with Go 1.25.2 and pinned Lattigo 6.2.0. It is an accuracy experiment. The candidate release itself uses three decryptions. The diagnostic also decrypts the original replies for score and phase comparisons. The reused B236 factor helper prepares eight polynomials, of which four enter the candidate. A complete timed comparison should use four prepared factors and put the trusted phase checks outside the candidate span. Uniform precision, circuit privacy for the ambient released phase and comparative security remain open. [Native log](../../benchmarks/batch-238-ci-quarter-reply.log) · [B049 measured baseline](../decisions/batch-049.md)

## Reproduce

The archived compiled source is `d5459df94050d81c74d443f2d2f0b1f3f2013be2`. Local receipt replay included verification of the retained executable SHA-256. The command below builds the current source and performs a fresh qualification with new cryptographic draws. Supply an unused absolute output directory in `MOLLU_B238_OUTPUT`.

```sh
export MOLLU_B238_ROOT="$PWD"
export MOLLU_B238_SOURCE="$(git rev-parse HEAD)"
mkdir -p "$MOLLU_B238_OUTPUT"
python3.12 -B tools/research_resources.py run \
  --owner mollu-b238-ci-quarter --kind experiment --cpu 1 --ram-mib 2048 \
  --scratch-mib 64 --wait-seconds 45 -- env GOMAXPROCS=1 GOGC=100 sh -eu -c '
    cd "$MOLLU_B238_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B238_OUTPUT/quantized.test"
    MOLLU_B238_RECEIPT="$MOLLU_B238_OUTPUT/raw.json" "$MOLLU_B238_OUTPUT/quantized.test" \
      -test.count=1 -test.v -test.run "^TestBatch238CIQuarter(CoefficientBasis|Reply)$"
  '
python3.12 -B -m experiments.replay_b238_ci_quarter_reply \
  --raw "$MOLLU_B238_OUTPUT/raw.json" --binary "$MOLLU_B238_OUTPUT/quantized.test"
python3.12 -B -m experiments.replay_b238_ci_quarter_reply --verify
```
