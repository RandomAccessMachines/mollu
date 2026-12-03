# Batch 203 · The consumer-specific inverse passes with one fewer Q limb

The compact CKKS path passed the trained first-block release and guard gates on all three paired native packets. Its serialized evaluation bank is **164,631,936 B smaller (10.14%)** than composed B177, and all six input ciphertexts are smaller by one Q limb each. Prepared coefficient storage increased by 21,495,808 B. The batch establishes a sampled correctness and provisioning result on Apple ARM64. Runtime and loaded memory require a separate experiment. [Frozen contract](203-consumer-rms-spec.md) · [Native receipt](../../benchmarks/batch-203-consumer-rms-raw.json) · [Replay](../../benchmarks/batch-203-consumer-rms-replay.json)

## Compatibility and evidence

The candidate keeps the B202 fit byte-for-byte and evaluates it at all physical head positions. Both public gamma plaintext branches have zero intended values on heads 1–7. B203 requires an accurate inverse only where that value has a head-zero consumer, caps inactive inverse magnitude at 8, and tests the actual post-gamma and post-normalization guards. Both arms retain all-slot complex energy accuracy and a strict real chart, the unchanged projected, residual, normalized, affine and trained layer gates, all feature releases, and the same output scale and level. The control retains its original all-head inverse gate. B202's original held-out failure reproduced under the new native candidate, where the inactive inverse differed from P15 by up to 0.00284110. Offline selection and the native protocol retained that packet. [B202 rejection](202-factored-rms.md) · [B177 release](177-delayed-first-layer.md)

The exact root-pair replay bounds the implemented profile's reconstructed coefficient difference by `3.609e-14` on the complex disk `|x| ≤ 1025/1024`. It interprets the stored centers, correction values and common scale factor as exact dyadics. The four real quadratics are evaluated via four shifted squares at Q10, two products at Q9, and one at Q8. Each product relinearizes and rescales. The inverse reaches Q7. The declared gamma encoding scale balances the changed inverse scale in the normalization product, and the shared trained suffix retains its Q6-to-Q0 contract. The removed interior basis limb is `17181442049`. A candidate key's sampler uses the same realized ternary coefficients recovered from centered Q0 and reencoded in the compact QP basis. The runner checks exact equality on all compatible QP limbs. Six cap-compatible Galois keys also match by actual serialized digest. The strong P15 control's warmup from the wrapper was checked bitwise against the unchanged B177 prefix code. [Exact fixture and factors](../../benchmarks/batch-203-consumer-rms-fixture.json) · [Go driver](../../experiments/quantized/stories_b203_consumer_rms_test.go)

| Native result, maximum across warmup and both packets | Composed P15 | Compact P8 | Candidate gate |
| --- | ---: | ---: | ---: |
| Gap complex error, all slots | 3.801e-6 | 3.565e-6 | 1e-5 |
| Energy coordinate complex error, all slots | 1.551e-5 | 1.296e-5 | 5e-4 |
| Inverse complex error on required slots | 4.164e-5, all | 8.261e-5, head zero | 5e-4 |
| Inactive inverse magnitude | All required | 4.58946 | 8 |
| Inactive post-gamma magnitude | 3.006e-6 | 2.775e-6 | 5e-4 |
| Inactive normalized magnitude | 9.600e-6 | 1.207e-5 | 5e-4 |
| Affine gate complex error | 4.862e-6 | 2.133e-5 | 5e-4 |
| Fitted layer complex error | 3.290e-4 | 3.690e-4 | 2e-3 |

The physical layout uses 16,384 complex slots at degree 32,768. It checks both physical replicas of the trained feature release. Each arm evaluates an archived repeated warmup, all 32 B183 holdout B pairs, and 32 disjoint pairs taken in frozen permutation order using only the P15 public admission conditions. No new fitting occurs. Both original-model relative gates pass. The final nonzero-head lanes are outside the B177 release contract, reaching about 7.07 in both arms. The inactive guard enforced here belongs to the normalized interface. This cut yields first-block features rather than downstream logits.

Actual gamma plaintext decoding uses the pinned 128-bit diagnostic encoder. The compact maximum inactive coefficient leakage in slots is about `1.14e-9` per gamma branch. The sum of local decoded gamma leakage products is bounded by `1.76e-9` on the recorded samples when multiplied by the separately decoded residual and adjoint. The observed gamma guard is much larger, about `2.77e-6`, and remains covered by the native gate. The difference is the measured local gamma multiplication/rescale residual in those decode coordinates. The simple ring-coefficient rounding implication `N/(2S_gamma)` assumes an exact transform and does not supply a certified total backend error bound. The encoded observations and actual chained gates cover the sampled outputs.

## Actual byte accounting

| Provisioned quantity | Composed P15 | Compact P8 |
| --- | ---: | ---: |
| Serialized evaluation bank | 1,624,303,966 B | 1,459,672,030 B |
| Ready six-ciphertext request | 54,529,428 B | 51,383,604 B |
| Q0 encrypted reply | 524,606 B | 524,606 B |
| Prepared public coefficient storage | 166,199,296 B | 187,695,104 B |
| Maximum exposed log2(QP) | 773.220662 | 739.220530 |

The native bank sizes match the B202 modeled cap calculation across the actual 15 Galois keys and relinearization. The compact bank contains no substitute full-width rows. The extra prepared bytes cover the four shift and four correction plaintexts. These quantities are actual serialized records and allocated public coefficient geometry. Neither describes worker RSS. The one shared-secret draw and its deterministic public roster do not certify uniform precision or the joint evaluation-key transcript. Product factorization and CKKS scale-aware scheduling are known. The result concerns the consumer contract and realized shorter prefix on this trained cut. [CKKS](https://eprint.iacr.org/2016/421) · [Prior polynomial scheduling](https://eprint.iacr.org/2020/1549)

## Reproduce

Protocol `df7e646f5369994544a3efce2a6b2e94fa2897f0`, Go and fixture source `389a96d6cae2603a43e725048aca8aa73d9335a9`, executed binary SHA-256 `714bcbf1bf0dbc43c7e7a89009fde37048255a20d9ddbf88b0f0fe7abdec4f8e`, and raw SHA-256 `c941b401f95ff625c8c310309d08970d6fb0dfd59ea51eedb3fb66df1fb05fe5`. macOS 27.2.1 arm64 on Apple M1 Max, Go 1.25.2, Lattigo v6.2.0, Python 3.12, NumPy 2.3.5. The native test passed under ordinary cooperative lease `f8bd7660-b9b3-4fde-b62f-113d41af99f8` with two CPUs and 9,216 MiB requested RAM. The binary ran composed first and sampled fresh native entropy. Neither the test duration nor its stage order serves as timing evidence.

```sh
lab="$PWD"
b203_checkpoint=../prune-fhe/build/session-v2/assets/stories260K.bin
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.stories_b203_consumer_rms --checkpoint "$b203_checkpoint" \
  --verify benchmarks/batch-203-consumer-rms-fixture.json
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_b203_consumer_rms \
  | diff - benchmarks/batch-203-consumer-rms-replay.json
export MOLLU_B174_CHECKPOINT="$(cd "$(dirname "$b203_checkpoint")" && pwd)/stories260K.bin"
export MOLLU_B203_FIXTURE="$lab/benchmarks/batch-203-consumer-rms-fixture.json"
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B170_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B174_FIXTURE="$lab/benchmarks/batch-174-paired-first-layer-fixture.json"
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
b203_output="$(mktemp -d)"
python3 tools/research_resources.py run --owner b203-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  go -C experiments/quantized test -p=2 -mod=readonly -c -o "$b203_output/quantized.test"
cd experiments/quantized
MOLLU_B203_RECEIPT="$b203_output/native.json" \
  python3 "$lab/tools/research_resources.py" run --owner b203-correctness --kind experiment \
  --cpu 2 --ram-mib 9216 --wait-seconds 90 -- \
  "$b203_output/quantized.test" -test.run '^TestBatch203ConsumerRMS$' -test.v -test.count=1
```

A complete performance comparison would pair fresh key draws and process order in a bound CPU window and load each deployment separately. It can distinguish lower high-prefix arithmetic cost from the added public preparation and obtain actual peak and resident memory.
