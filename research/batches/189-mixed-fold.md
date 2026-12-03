# Batch 189 · One high-level fold still misses the gap contract

The fixed K64 mixed schedule failed the all-slot complex gap gate on both the archived edge packet and the fresh packet. The fully delayed weighted control passed with the very same realized products. Composed CKKS also passed. The mixed projection bank was **41,944,416 B smaller** than fully delayed, but this configuration does not earn a successor or timing experiment. All eight native evaluations completed under one fresh key block, then the preregistered stop rule withheld the second block. [Protocol](189-mixed-fold-spec.md) · [Native receipt](../../benchmarks/batch-189-mixed-fold-raw.json) · [Replay](../../benchmarks/batch-189-mixed-fold-replay.json)

| Route | Archived edge gap | Fresh packet gap | Archived projection component | Fresh projection component | Serialized projection bank |
|---|---:|---:|---:|---:|---:|
| Composed | `4.322219e-6` | `3.505013e-6` | `2.952839e-4` | `3.444804e-4` | 1,189,127,494 B |
| Fully early K64 | `1.238078e-5` | `1.482189e-5` | `3.979614e-4` | `3.494226e-4` | 1,104,190,054 B |
| Mixed K64 | **`1.024825e-5`** | **`1.043396e-5`** | `3.663443e-4` | `3.425013e-4` | 1,125,162,262 B |
| Fully delayed B177 | `7.307588e-6` | `5.115452e-6` | `3.075696e-4` | `3.451134e-4` | 1,167,106,678 B |

The gap gate is `1e-5`. Every occupied Q12 projection passes the unchanged `5e-4` component gate at scale `2^34`. Both distinct-packet public codec checks pass at `3.565899e-6` and `4.903206e-6` under `5e-5`, so this outcome is distinct from the extra repeated-layout codec diagnostic in B183. The fresh fixture is disjoint from B132 and B183 and the two B178 witnesses. It reaches `0.9130321` in normalized head magnitude and `3.441002e-4` ideal projection component error. The original edge packet serves as the historical checkpoint. [Fresh fixture](../../benchmarks/batch-189-mixed-fold-fixture.json) · [B183 disposition](183-b179-holdout.md)

## Same-product attribution

The three weighted routes share byte-identical input ciphertexts and one realized product per packet. Mixed and fully delayed have identical decoded diagnostics through their common Q19 fold by 256. Its locally injected complex residual reaches only `2.264e-15`. The next two mixed folds, at Q18 after the rescale, inject much larger errors. The maximum local residual was `4.618e-6` for fold by 512 and `5.061e-6` for fold by 1024 across the two packets. The fully delayed versions of those folds remain at Q19 and have a combined largest local residual of `2.838e-15`. The observed contribution replay matches the actual decoded terminal errors within `1.541e-15` over all slots. The unit is the normalized decoded gap. These residuals include the effects of decode, so they characterize the measured boundaries rather than a standalone key-switch noise distribution. [Dot source](../../experiments/quantized/stories_b189_mixed_fold_test.go) · [Stage replay](../../benchmarks/batch-189-mixed-fold-replay.json)

The fixed B183 failure slot 1911 passed in this mixed draw at `3.0861e-6`. The archived packet's new mixed maximum was at token pair (282,212), head 5, replica one, slot 8364. The fresh mixed maximum was at (261,181), head 7, slot 5619. At that common probe the fully delayed error is `4.8025e-6`. The table shows actual mixed complex contributions propagated through the remaining public folds, in units of `1e-6`.

| Source | Real | Imaginary |
|---|---:|---:|
| Shared weighted product | -0.6546 | -5.1295 |
| Q19 fold by 256 | 0.0000 | 0.0000 |
| Earlier rescale | 0.9107 | -1.9283 |
| Q18 fold by 512 | 2.7833 | -3.3762 |
| Q18 fold by 1024 | 1.0121 | 0.8188 |
| Total | 4.0515 | -9.6152 |

The Q18 fold by 512 and the earlier rescale reinforce the product's imaginary residual at this probe. The final fold partially cancels it. Comparing maxima alone would lose those signs. The experiment controls rescale placement and the compatible key restrictions on the same product. It supplies neither a probability for the failure nor a result for a different mixed placement.

## Deployment scope and decision

Both Q18 child keys preserve the actual Q and P coordinates of their Q19 parents. Each saves 20,972,208 serialized bytes. The measured mixed projection bank therefore saves 41,944,416 B against fully delayed and 63,965,232 B against composed. Extending the same accounting to the existing first-block key union forecasts 1,560,338,734 B. Actual loading, downstream numerical correctness, resident memory, latency, uniform precision, and joint security remain open. B189 gives a negative numerical decision for the fixed two-cap policy. Keep fully delayed B177 and composed as the relevant CKKS controls.

A distinct policy that leaves only the last fold at Q18 still has an executable test. Its complete-bank forecast would rise to 1,581,310,942 B, a remaining saving of 20,972,208 B relative to fully delayed. Consider that smaller intervention only if one reclaimed cap is valuable enough. Its rescale position and observed error would require fresh evidence.

## Reproduction

Optimization handoff from base `08cc8cf797bfa460556e5bd3c506619519080a88`. Protocol `96ce8e029feeb75e88e8c0e63eb1755c65f33a2b`, fixture `4027f7b`, native source `67a98589f4b066503f6b719fac18b059543dcc30`. The fixture SHA-256 is `8584bf7bbc3bcec381a048d1f16d32f7dc721975cac9eb12d405512bf4e3fdcb`. The executable and raw receipt SHA-256 values are `695660238bcbc6a7ebe4adeecf9d4ef1f70f989f814e5ae55ba8f2b265a18378` and `681b96cb6040efb7753c8a9c88752858dcd602aabc7b97b97aad41f99c055575`. The native run used Go 1.25.2, Lattigo 6.2.0, macOS 27.2.1 arm64, and an Apple M1 Max. The allocator used ordinary lease `2398e5b6-88ac-4f0f-8510-75d1d98c68a4` at two CPUs and 6,144 MiB requested RAM. Independent Verification matched the binary and source leaves and replayed the observed probe contributions and bank accounting.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.stories_b189_mixed_fold --checkpoint /path/to/stories260K.bin \
  --verify benchmarks/batch-189-mixed-fold-fixture.json
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_b189_mixed_fold | diff - benchmarks/batch-189-mixed-fold-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
allocator="$lab/tools/research_resources.py"
python3 "$allocator" run --owner b189-build --kind build --cpu 2 \
  --ram-mib 4096 --scratch-mib 1024 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -c -o "$scratch/quantized.test"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B189_B177="$lab/benchmarks/batch-177-delayed-first-layer-diagnostic-raw.json"
export MOLLU_B189_FIXTURE="$lab/benchmarks/batch-189-mixed-fold-fixture.json"
export MOLLU_B189_RECEIPT="$scratch/pilot.json"
python3 "$allocator" run --owner b189-check --kind experiment --cpu 2 \
  --ram-mib 6144 --wait-seconds 90 -- "$scratch/quantized.test" \
  -test.run '^TestBatch189MixedFold$' -test.count=1 -test.v
```

The archived Go evaluation exited with rejection after writing the complete evidence. A future invocation issues fresh keys. The Python replay validates the archived trial with exact hashes, integer operands and frozen numerical gates.
