# Batch 179 · Qualify the early dot at a different scale

The later held-out run closes the fixed all-early profile for the
broader frozen input contract. The passing pilot and serialized
key measurements here remain evidence for their original inputs.
[B183 qualification](183-b179-holdout.md)

The lower-cap weighted CKKS route passed the fixed stage pilot and a separate complete first-block correctness draw. Both full runs use the archived encrypted input contract from B177 and return the same output shape. The candidate bank serialized to **1,539,366,526 B**, down **84,937,440 B (5.23%)** from the composed control. It saves **62,916,624 B** against B177's delayed weighted bank. Timing and resident-memory comparisons remain open. The largest qualifying early gap was `9.869945e-6` against `1e-5`. Keep the composed route as the latency and precision reference.
[Frozen protocol](179-early-dot-scale-spec.md) · [B177 incumbent](177-delayed-first-layer.md) · [Stage raw](../../benchmarks/batch-179-early-dot-scale-raw.json) · [First-block raw](../../benchmarks/batch-179-early-dot-first-layer-raw.json)

## Actual scale transfer

B176 showed that the rotations performed after the rescale inject more decoded error than the same rotations at the pre-rescale product scale. B179 keeps the early rescale and gives the Q18 gap an extra quarter bit by changing the shared power schedule from K=64 to K=16. The Q14 T16 scale rises by a factor of 16 and both weighted value ciphertexts use four bits less scale. The mathematical output remains `mean + D·P47(gap)`. To retain the same mean ciphertext scale for the final addition, the implementation multiplies the mean's coefficients and scale by 16 at Q12. This uses one extra scalar ciphertext operation at Q12. The P47 factorization, Q13 weighted merge and Q12 output match B177. The stock coefficient codec measured `1.545017e-5` maximum occupied scalar deviation on the packet, compared with `3.291454e-6` at the previous scale and a fixed `5e-5` codec gate. The decoded value-difference error reached `4.851949e-6` in the stage pilot.
[Scale specification](179-early-dot-scale-spec.md) · [Exact P47 factorization](168-shared-weighted.md) · [Native codec](../../experiments/quantized/stories_early_dot_scale_test.go)

The stage pilot forks the same relinearized candidate product and uses the same encrypted Q/K/V across its early and late choices. Each Q18 dot key is a physical restriction of its actual Q19 counterpart with retained Q and P coordinates checked. The composed arm keeps the stock solver and has distinct scale-specific Q/K/V encryption and a Q20 relinearization key. It shares the dense secret and compatible Q19/high and Q12/head keys. Both replicas of the 32-query packet and the disjoint warmup are checked. The largest local fold residual of the two early samples was `4.026910e-6`, whereas the late control's was `1.781488e-15`. The gate passes on this draw with the early round-off still present. It supplies no distributional estimate of a narrow precision margin. The earlier K=64 early evidence used other key draws and provides no same-product comparison for the scale change. [Pairing and stage replay](../../benchmarks/batch-179-early-dot-scale-replay.json)

| Case | Composed gap | Early gap | Late gap at K=16 | Early projection component |
|---|---:|---:|---:|---:|
| Stage warmup | `3.984573e-6` | `9.869945e-6` | `3.967024e-6` | `2.237552e-4` |
| Stage packet | `3.411673e-6` | `9.332531e-6` | `5.548564e-6` | `2.992517e-4` |
| First-block warmup | `3.262683e-6` | `9.770063e-6` | — | `2.258793e-4` |
| First-block packet | `3.357641e-6` | `9.775306e-6` | — | `3.016128e-4` |

The first-block run uses the real Q12 projection, independently encrypted skip shared by both arms, existing RMSNorm and SwiGLU computations, and the final residual at Q0. Both arms pass every B177 gate. The early route's fitted-layer maximum complex error was `3.466031e-4` on the packet and `3.082614e-4` on the warmup, under `2e-3`. The composed values were `3.138801e-4` and `4.824651e-4`. The candidate's worst packet-row relative deviation from the original model was 2.4566%, within the existing model comparison gate. The norms cover the specified occupied head-zero outputs. The exact layout and branch arithmetic use the previously checked B168 and B174 results. The new evidence is sampled CKKS correspondence under fixed parameters. [First-block source](../../experiments/quantized/stories_early_dot_scale_successor_test.go) · [Layout statements](../../Mollu/PairLayer.lean)

| Complete first block | Composed | B177 delayed weighted | B179 early weighted |
|---|---:|---:|---:|
| Serialized evaluation bank | 1,624,303,966 B | 1,602,283,150 B | 1,539,366,526 B |
| Serialized request | 54,529,428 B | 54,005,124 B | 54,005,124 B |
| Serialized reply | 524,606 B | 524,606 B | 524,606 B |
| Dot rotation cap (three keys) | Q19 | Q19 | Q18 |
| Relinearization cap | Q20 | Q19 | Q19 |

The Q18 restriction reduces each of the three serialized native keys from 220,208,672 B to 199,236,464 B. All other Galois bytes agree. The Q20 to Q19 relinearization reduction accounts for the remaining 22,020,816 B against composed. Both banks share one test process. We measured serialized sizes. Per-arm loaded residency, peak RSS, key transfer and workload runtime remain unmeasured. Both correctness runs used ordinary cooperative leases. The two draws use the same public fixture and fresh keys and encryptions. Concrete security of the compared key transcripts, uniform precision, generalization to other tokens, and a paid next layer are open.

## Reproduction and handoff

Optimization evidence for the Research Director and independent Verification. Base `391fdfdf`, preregistration `5087c973`, stage source `6a4f1c9`, full source `c498963`. Both native runs used macOS 27.2.1 arm64, Apple M1 Max, Go 1.25.2 and Lattigo 6.2.0. The stage and full correctness leases were `1b944a6b-9337-4e5d-9ef9-e784b2531418` and `7c4a11c8-8e55-4ba1-9b76-582aad935d3f`. The archived stage/full raw SHA-256 values are `b86e3d2e9cc65e8d05e9f0a117cb3e435845e80ff67a046bdb51ec50c119e3a7` and `339a20df410aaf6e862c7bb43178e7bd3550573774f4c0d8f010bf27e37678f1`. Source leaf and binary hashes are in the receipts. No platform or verification result is inferred from these native runs.

```sh
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_early_dot_scale \
  | diff - benchmarks/batch-179-early-dot-scale-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
allocator="$lab/tools/research_resources.py"
python3 "$allocator" run --owner b179-build --kind build --cpu 2 \
  --ram-mib 4096 --scratch-mib 1024 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -c -o "$scratch/quantized.test"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B154_B132="$lab/benchmarks/batch-132-terminal-packed-attention-fixture.json"
export MOLLU_B154_FIXTURE="$lab/benchmarks/batch-154-projection-fixture.json"
export MOLLU_B179_B177="$lab/benchmarks/batch-177-delayed-first-layer-diagnostic-raw.json"
export MOLLU_B179_RECEIPT="$scratch/pilot.json"
python3 "$allocator" run --owner b179-pilot --kind experiment --cpu 2 \
  --ram-mib 5120 --wait-seconds 90 -- "$scratch/quantized.test" \
  -test.run '^TestBatch179EarlyDotScale$' -test.count=1 -test.v

# Continue if the recorded stage contract passes.
export MOLLU_B179_STAGE_PILOT="$scratch/pilot.json"
export MOLLU_B170_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B174_FIXTURE="$lab/benchmarks/batch-174-paired-first-layer-fixture.json"
export MOLLU_B174_CHECKPOINT="/path/to/stories260K.bin"
export MOLLU_B179_FULL_RECEIPT="$scratch/full.json"
python3 "$allocator" run --owner b179-full --kind experiment --cpu 2 \
  --ram-mib 6144 --wait-seconds 90 -- "$scratch/quantized.test" \
  -test.run '^TestBatch179EarlyDotFullLayer$' -test.count=1 -test.v
```

Fresh reproduction samples independent cryptographic keys and retains a numerical failure. The new adapter has the same stride-256 layout and Q12 scale-2^34 projected interface. Its Q19 query, Q18 dot caps and Q14 scale-2^29 value ingress require distinct provisioning. The 206.968 ms B168 comparison still governs the different terminal N=16,384 projection. No Prune default was changed. Before any paired latency campaign or promotion of the smaller bank, test the fixed configuration against prospectively declared unseen in-domain fixtures and independent fresh keys, with the same gap tolerance. The roughly 1.3% worst sampled gap margin makes this the strongest next discriminator.
