# Batch 249 · Encrypted CKKS residual and RMS energy

The query-fast CKKS layout passed both fresh draws on the 32 prepared Stories260K rows. The evaluator produced all 2,048 real residual features and all 32 pre-inverse RMS energies in one encrypted chain. Both ciphertexts remained available for a successor, with replicated values across the physical slots. The first native transaction with both frames and the seeded keys was **7,080,902 B**. With the keys installed, that packet was **2,360,950 B**. The experiment ends at the encrypted RMS coordinate. [Frozen protocol](249-ckks-rms-energy-spec.md) · [Native evidence](../../benchmarks/batch-249-ckks-rms-energy-raw.json) · [Replay](../../benchmarks/batch-249-ckks-rms-energy-replay.json)

## Layout and stage checks

The packed B247 product and encrypted offset first occupy `q+32(f+64h)`. Two cyclic head folds at 2,048 and 4,096 give all four head-pair contributions in every corresponding position. Adding the conjugate and doubling the decode scale removes the ideal imaginary cross terms. After squaring and dropping `q₁`, the six cyclic feature shifts at `32×{1,2,4,8,16,32}` cover all 64 features for each query. Some paths wrap into another head block, which holds the same residual. The exact replay enumerates the accessed indices. Thus reducing the features needs no mask and every output slot belongs to a known query. The final scale factor of seven and public bias produce B170's chart `((Σ_r x_r²)/64 + 1e-5 − 9/64)/(7/64)`. The largest ideal square sum is 11.60233, below half the level-zero real coefficient radius for the unnormalized sum. [B247 packed product](247-direct-prepared-ckks.md) · [B170 chart](170-projected-residual-rms.md) · [Existing slot identities](../../Mollu/FeaturePanels.lean) · [CKKS](https://eprint.iacr.org/2016/421) · [Packed matrix arithmetic](https://eprint.iacr.org/2018/1041)

`feature_rotation_mod_head_block` proves that projecting a cyclic feature shift to one head block preserves the query and wraps the feature index. The physical reference checks the final degree-16,384 ring's wrap from slot 8,191. Rotation, rescaling and decoded precision are checked on the native run, with ideal head replication used in the layout argument. [Frozen theorem statement](249-feature-readout-spec.md) · [Lean and boundary instance](../../experiments/ReferenceFeaturePanels.lean) · [Independent review](../reviews/batch-249-independent.md)

| Draw | Residual complex model error | Residual complex prepared error | Normalized energy complex model error | Energy complex prepared error |
|---|---:|---:|---:|---:|
| 0 | `3.211512e-4` | `3.379194e-5` | `1.846909e-4` | `2.912488e-5` |
| 1 | `3.179483e-4` | `3.306463e-5` | `1.969721e-4` | `1.988221e-5` |

All 32,768 retained complex slots satisfy their `5e-4` gates. The maximum absolute imaginary energy component is `3.67e-10`. The observed normalized energy coordinates stay between −0.784393 and 0.371862. The clear prepared/model energy chart already differs by up to `1.846288e-4`. The replay independently recomputes both references, verifies the pinned B170 model energy against the original residual features and applies the complex gates to the full decoded samples. The server completes both stages before the trusted client decrypts either. Both frames have degree one. The residual stays at level 1 with scale `2^51`. The energy is at level 0 with scale `7·2^102/9007199253921793`. The consumed level and absence of inverse stages preclude treating this profile as a complete RMSNorm deployment.

## Key and frame accounting

The standard CKKS profile uses physical degree 16,384, `Q=[36028797017456641,9007199253921793]` and `P=[9007199252840449]`. One same-secret relinearization key serves both multiplications. Two head shifts and one conjugation use three more keys at level 1. The six feature keys use level 0. Stock mask-seeded frames were serialized, restored and expanded before evaluation. The expanded bank contains 9,437,184 coefficient bytes and has 9,438,736 B native serialized size. These are key allocations and object bytes. The experiments measure neither whole-process residency nor CPU performance. The tight model uses bit-exact coefficient packing of each actual limb with unchanged native overhead, including the transmitted seed. No different tight packet or transport was deployed.

| Cost boundary | Native bytes | Tight payload with native headers |
|---|---:|---:|
| Prepared request | 1,573,866 | 1,328,106 |
| Seeded evaluation keys | 4,719,952 | 3,966,288 |
| Residual state frame | 524,622 | 442,702 |
| Energy state frame | 262,462 | 225,598 |
| First packet, both frames | 7,080,902 | 5,962,694 |
| Recurrent packet, both frames | 2,360,950 | 1,996,406 |
| First packet, energy-only release | 6,556,280 | 5,519,992 |
| Recurrent packet, energy-only release | 1,836,328 | 1,553,704 |

B247's 1,180,936 B terminal path has neither an evaluation-key bank nor an encrypted energy result. B246's 8,400,648 B prepared first packet releases exact signed residual fragments at a different boundary. B249 is a paid CKKS control for encrypted energy; those packet totals do not rank equivalent successors. Its exposed key transcript includes `s²→s`, nine automorphic source secrets switched to `s`, and the declared levels over Q and P. Uniform decoded precision and concrete joint security remain open.

An unpaired conjugate-invariant CKKS model fits 16,384 real slots at the same physical degree. It needs three head rotations at 2,048, 4,096 and 8,192 and no conjugation. With `Q=[36028797017456641,9007199252840449]` and `P=[9007199252119553]`, all primes support 65,536th roots and preserve the modeled key and limb-width counts. The resulting energy has a different scale because real extraction needs no doubling. This model has no native accuracy or runtime receipt. An unpaired standard-CKKS alternative would need two 8,192-slot packs or a degree-32,768 ring. The surviving result is the workload-specific mask-free layout and its paid CKKS execution using standard arithmetic.

## Reproduction

The local run compiled source `96f1d1697990eb707319c4a0629a167b115e69d5` with Go 1.25.2 and Lattigo 6.2.0 on macOS ARM64. Executable SHA-256 `7f93fd22dadd497a31771b8925f9948467a4ceafbf51e32c6c326f3821c61a04`. CPython 3.12 replayed the retained executable binding and all-slot evidence. Use this endpoint to compare the paid modular energy path in the next batch. Applying the B210 inverse to the replicated chart requires a separately provisioned higher level and a preserved residual branch. [Execution log](../../benchmarks/batch-249-ckks-rms-energy.log) · [B210 inverse control](210-isolated-first-block.md)

```sh
python3.12 -B -m experiments.replay_b249_ckks_rms_energy --verify --require-admission

export MOLLU_B249_ROOT="$PWD"
export MOLLU_B249_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B249_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b249-rms --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 96 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B249_OUT/fixture.json"
    cd "$MOLLU_B249_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B249_OUT/quantized.test"
    MOLLU_B249_FIXTURE="$MOLLU_B249_OUT/fixture.json" MOLLU_B249_B170="$MOLLU_B249_ROOT/benchmarks/batch-170-residual-rms-fixture.json" \
      MOLLU_B249_RECEIPT="$MOLLU_B249_OUT/native.json" "$MOLLU_B249_OUT/quantized.test" \
      -test.run "^TestBatch249CKKSRMSEnergy$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b249_ckks_rms_energy \
  --raw "$MOLLU_B249_OUT/native.json" --binary "$MOLLU_B249_OUT/quantized.test" --require-admission
```
