# Batch 209 · Scalar inverse factors preserve the trained encrypted contract

The fixed scalar receiver passed all native B203 consumer gates and eliminated **22,020,096 B of persistent factor-polynomial coefficient capacity** in the candidate plan. It uses eight binary64 constants totaling 64 B. The gamma and trained MLP still reference 165,675,008 B of common prepared coefficients. Both tested arms share the actual 1,459,672,030 B compact key bank. This is a one-draw native correctness and preparation result. [Frozen specification](209-scalar-metadata-spec.md) · [Native receipt](../../benchmarks/batch-209-scalar-metadata-raw.json) · [Replay](../../benchmarks/batch-209-scalar-metadata-replay.json)

## Exact receiver differential

The fixed code allocates its scalar receiver at the input degree and level, copies the exact input metadata, and calls Lattigo `Add`. This lets the evaluator copy the mask once. At N=1024, deterministic no-key probes covered the eight constants at both actual factor scales and in the exact compact Q/P basis. The default `AddNew` receiver reproduced the wrong scale tag `17179869184` on every probe while retaining the same RNS coefficient words as the corrected receiver. The corrected scalar and constant-vector paths agree bitwise, including metadata. The native N=32,768 comparisons then gave **24/24 bit-identical** results, each for the same entering ciphertext and the same broadcast constant. All constant body patterns and unchanged masks were checked in every active limb. The smallest exact distance from a rounding half-integer among the tested factors was `0.028347862206091808` integer units. The observed match concerns these two scales and eight constants. [B207 counterexample](207-native-scalar-factor.md) · [No-key preflight](../../benchmarks/batch-209-scalar-receiver-preflight.json) · [Lattigo scalar and plaintext branches](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go)

## Trained broadcast comparison

The legacy arm retains head-dependent factor vectors. The scalar arm broadcasts the same archived head-zero polynomial to all heads. The distinction matters because the full factor polynomials differ on inactive slots. The two arms used the same realized six ciphertext inputs and the same hashed energy, residual, adjoint and gamma ciphertexts. The runner checked shared state byte-for-byte before and after the branches. All warmup, holdout B and fresh packets pass the energy, active inverse, guard, and trained output gates in both arms. The trained cut returns Q0 and scale 2^34.

| Maximum across three native packets | Head-dependent vectors | Broadcast scalars | Gate |
| --- | ---: | ---: | ---: |
| Active inverse complex error | 8.767e-5 | 8.208e-5 | 5e-4 |
| Inactive inverse magnitude | 4.58946 | 4.58880 | 8 |
| Post-gamma inactive magnitude | 3.018e-6 | 3.018e-6 | 5e-4 |
| Normalized inactive magnitude | 1.121e-5 | 1.074e-5 | 5e-4 |
| Fitted layer complex error | 4.111e-4 | 4.184e-4 | 2e-3 |

The two evaluated inverse ciphertexts differ by up to `2.030e-5` in active slots and `0.00242763` in inactive slots. The maximum active fitted-layer difference between their actual decrypted results was `4.884e-4`. The identical-input constant-add checks and the two different full-branch outputs are separate observations. The B205 exact model concerns the ideal head-zero operation and its inactive magnitude bound. Native encoding, switching, rescale and downstream rounding explain why the tested branches have separate accuracy gates in actual CKKS. [B205 exact chart](205-broadcast-inverse.md) · [B203 consumer contract](203-consumer-rms.md)

The actual allocated vector factor capacity is four Q10 arrays and four Q9 arrays at 32,768 coefficients per limb. The candidate owns zero factor arrays. Its 165,675,008 B shared coefficient footprint is 524,288 B below the archived composed P15 coefficient preparation before the 64 scalar bytes are counted. The inverse still executes eight factor additions, seven products and seven rescales. The differential worker retains the legacy vectors and creates additional audit plaintexts. A smaller deployed live heap or isolated worker peak remains unmeasured. The byte result comes from operand geometry and stock scalar arithmetic, with no new evaluation-key exposure in the paired block. Joint security, uniform CKKS precision, and paired runtime remain open.

## Reproduction

Protocol `f496779e9e20cf37f562e0e774ea41ebc2511d47`, compiled source `90fcd40e836408acb1ebe2d8f477ece95669e1f3`, executable SHA-256 `c123c6cc675e04f490abafff5a648408836bec36579bebe323a0eaf0d8931b38`, no-key artifact SHA-256 `ab3ac5d1bc6c2ef9d3194c148e9d8e409f5f0a5f867cae3adf2b073efb87fd57`, and full raw SHA-256 `cb58e4ba35b195135eceda351e4f37650aaf3e7385ffc1caf603582070e3c6cc`. The native run was Go 1.25.2 and Lattigo v6.2.0 on Apple M1 Max macOS arm64. It held ordinary cooperative lease `8e3696c7-d0d3-45fd-b1fe-2d3971366096` with two CPUs, 6,144 MiB requested RAM, GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=4000MiB. The public fixture is fixed and the one native secret and encryption draws are fresh.

```sh
set -euo pipefail
lab="$PWD"
b209_out="$(mktemp -d)"
export MOLLU_B203_FIXTURE="$lab/benchmarks/batch-203-consumer-rms-fixture.json"
export MOLLU_B207_RAW="$lab/benchmarks/batch-207-scalar-factor-raw.json"
export MOLLU_B205_RECEIPT="$lab/benchmarks/batch-205-broadcast-inverse.json"
export MOLLU_B170_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B174_FIXTURE="$lab/benchmarks/batch-174-paired-first-layer-fixture.json"
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B174_CHECKPOINT=/path/to/stories260K.bin
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
python3 tools/research_resources.py run --owner b209-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  go -C experiments/quantized test -p=2 -mod=readonly -c -o "$b209_out/quantized.test"
cd experiments/quantized
MOLLU_B209_SMALL="$b209_out/preflight.json" \
  python3 "$lab/tools/research_resources.py" run --owner b209-preflight --kind verification \
  --cpu 1 --ram-mib 768 --wait-seconds 90 -- env GOMAXPROCS=1 \
  "$b209_out/quantized.test" -test.count=1 -test.run '^TestBatch209ReceiverPreflight$'
MOLLU_B209_PREFLIGHT="$b209_out/preflight.json" MOLLU_B209_RECEIPT="$b209_out/native.json" \
  python3 "$lab/tools/research_resources.py" run --owner b209-native --kind experiment \
  --cpu 2 --ram-mib 6144 --wait-seconds 90 -- \
  "$b209_out/quantized.test" -test.count=1 -test.run '^TestBatch209ScalarFactors$'
cd "$lab"
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_b209_scalar_metadata \
  | diff - benchmarks/batch-209-scalar-metadata-replay.json
```

The deterministic no-key test, one complete encrypted comparison, and exact archive replay passed. The replay rejected a modified rounded scalar coefficient. It binds the published receipt to the successful Go completion log. Fresh runs require a successful test process in addition to the JSON status. The supported addition removes vector factor preparation from the compact first block. A separately reserved timing comparison still needs the strong delayed B177 control and isolated preparation and memory accounting.
