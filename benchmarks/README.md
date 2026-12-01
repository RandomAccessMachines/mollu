# Batch 001 CPU evidence

## CKKS refresh and projection

Measured 2026-12-01 on an Apple M1 Max with macOS ARM64, Go 1.25.2 and Lattigo v6.2.0. Results are medians of seven separately timed Go bench sample means per row. Each shape uses a matched input and evaluator-key superset for both paths. The benchmark uses one Go scheduler thread with `-cpu=1` and 350 ms per sample. The order is grouped by variant.

| Workload | Path | Full refresh + projection (ms) | Suffix after EvalMod (ms) | Useful full slots/s |
| --- | --- | ---: | ---: | ---: |
| Aligned | Separate | 16.336 | 1.425 | 7,836 |
| Aligned | Fused | 16.079 | 1.281 | 7,961 |
| Expanding | Separate | 16.561 | 1.710 | 7,729 |
| Expanding | Fused | 17.585 | 2.778 | 7,279 |

The aligned full timing ranges overlap (16.256–16.426 ms and 16.011–16.327 ms). The aligned suffix is about 10% faster in median sample means. The expanding suffix is about 62% slower. Full runs include the prefix and input copy. Suffix timing uses one untouched pair of already evaluated EvalMod outputs. Setup, public mask composition and encoding, key generation, input encryption and correctness decryption are outside both timers. [Raw timings](ckks-refresh-m1-max.txt), [Machine-readable reduction and range](ckks-refresh-m1-max.json)

| Workload | Path | Compared suffix rotations | Public mask products | Encoded mask coefficient bytes | Required Galois keys | Required serialized Galois bytes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Aligned | Separate | 5 | 10 | 192,512 | 14 | 8,870,624 |
| Aligned | Fused | 4 | 8 | 163,840 | 14 | 8,870,624 |
| Expanding | Separate | 10 | 24 | 393,216 | 15 | 9,504,240 |
| Expanding | Fused | 22 | 128 | 2,621,440 | 25 | 15,840,400 |

The compared suffix counters cover the last SlotsToCoeffs factor and the application map. Required Galois keys count the whole program including the shared stages and complex conjugation. Both variants allocate the same complete evaluation-key superset for their shape, 10,146,237 serialized bytes aligned and 17,749,725 bytes expanding. The required-key bytes are a sum over the subset and exclude relinearization and encapsulation keys. Encoded mask coefficient storage uses the allocated $Q,P$ limbs. Go `B/op` counts allocations, and peak live memory is open.

The profile uses $N=256$, 128 full complex slots, input level 0, log scale 39, log message ratio 10, and stock CKKS refresh with a three-factor final decode. The fixture uses a 64-weight ternary secret and symmetric input encryption. The common toy profile is unestimated. Both normalized variants output level 2 at the same default scale and degree. The fused path before level drop restores level 3 and passes the same checks. The stock tail uses one more rescale because it applies the public projection separately. Lattigo's native last DFT factor uses four rotations, optimal for its eight active offsets within the one-layer BSGS model. The encoded standalone projection and fused final factor pick the fewest rotations over all supported power-of-two split widths, then a smaller distinct key set.

Over ten repetitions with fresh keys, four input profiles per shape were checked against a clear linear application. Worst absolute errors for aligned separate/fused were $2.8560\times10^{-6}$ and $2.8558\times10^{-6}$. For expanding separate/fused they were $2.9668\times10^{-7}$ and $2.9661\times10^{-7}$. This was zero observed errors exceeding $10^{-5}$ on 40 inputs per shape and variant. It is finite numerical evidence with no tail estimate. The two shapes have different projections and their errors are interpreted only within each paired comparison. [Correctness logs](ckks-refresh-correctness-m1-max.txt), [Methods](../research/fusion.md)

Recreate the summary JSON from new or saved raw files.

```sh
python3 tools/summarize-bench.py \
  benchmarks/ckks-refresh-m1-max.txt benchmarks/ckks-refresh-correctness-m1-max.txt
```

## Exact experiments

`exact-batch-001.json` records finite cross-checks of the modular slot vectors, least declared public precision costs, rectangular matrix contraction, rebased BSGS scheduling, and rejected shared-mask model. `tools/verify.sh` recreates these outputs in `.check/exact.json`. The exact results support the reference semantics and counterexamples. [Exact transcript](exact-batch-001.json), [Reference source](../experiments/Reference.lean)
