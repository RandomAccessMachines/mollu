# Batch 263 · Contract prepared head shards before storing the residual and energy

An ordinary degree-4,096 CKKS layout passed both output gates on the fixed 32-query Stories260K fixture at all three tested auxiliary profiles. It reduced native round-trip object bytes from 2,360,950 to 1,379,914 per use, including the extra request ciphertexts. With the no-P key bank it reduced first-use object bytes to 2,954,362 from 6,556,390. The small-P singleton control was smaller still at 2,036,058 first-use bytes. Retain the layout as a qualified prepared-workload control and keep the no-P variant for lower modulus exposure. The sampled data support no security-matched, runtime, or native whole-model ranking. [Frozen protocol](263-sharded-ckks-rms-spec.md) · [Small-ring native receipt](../../benchmarks/batch-263-paired-head-raw.json) · [Fresh B254 control](../../benchmarks/batch-263-paired-head-b254-control.json) · [Arithmetic replay](../../benchmarks/batch-263-paired-head-replay.json) · [Independent review](../reviews/batch-263-independent.md)

## Algebra and deployment boundary

Write each gain or difference ciphertext phase as `a+b*s` under one degree-4,096 secret. Form the two-term product of the complex pairs at each query-feature position, then add all four degree-two coefficient vectors. Evaluation at `s` is additive and sends each product vector to the product of its phases by `Mollu.CorrectionBasis.multiply_phase`. This proves equality before relinearization for arbitrary error-bearing input phases. Relinearize once, add the encrypted offset, and use `(x+conj(x))/2` to retain the real residual. Each ideal real pair product is `g_j d_j + g_(j+4) d_(j+4)`. The independent exact script reconstructed all 2,048 F46 words, checked every fold exit's 64 distinct source features, and checked 96 lazy-product phases with arbitrary drawn masks and negacyclic wraps. The actual small-ring square, rescale, composed feature fold, serialized degree-one residual and energy all passed independently decoded complex gates. [Existing ring proof](../../Mollu/CorrectionBasis.lean) · [Exact fixture and receipt checker](../../experiments/replay_b263_paired_head.py) · [Go driver](../../experiments/quantized/stories_b263_small_ring_paired_heads_test.go)

The evaluator receives the same kinds of owner-prepared data as B254, including the gain. Each arm issues symmetric ciphertexts under a fresh full iid ternary secret, using the stock discrete-Gaussian error. The new ordinary output has one copy of each logical residual and the regular within-query energy replication. B254 preserves four redundant head panels. A successor can consume the former as a normal ciphertext over the smaller ring, subject to its layout and remaining levels. A successor that still requires the original degree and secret needs a separate conversion. The experiment releases the two ordinary encrypted states and excludes that conversion and inverse RMS. B045 already evaluated direct coefficient contraction as the incumbent to a materialized relative extension, and nGraph-HE2 already demonstrates complex CKKS pairs. This result is a prepared-workload layout and measured native-object comparison on stock CKKS. [B045 direct control](045-traced-continuation.md) · [nGraph-HE2 complex packing](https://arxiv.org/abs/1908.04172) · [Pinned Lattigo RLWE security defaults](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/security.go)

| Arm | Seeded keys (B) | Expanded key coefficients (B) | Request (B) | Reply (B) | First use (B) | Reuse (B) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| B254 compact | 4,195,440 | 8,388,608 | 1,573,866 | 787,084 | 6,556,390 | 2,360,950 |
| No P, radix 16 | 1,574,448 | 3,145,728 | 1,182,654 | 197,260 | 2,954,362 | 1,379,914 |
| P = 65,537, radix 28 | 1,311,856 | 2,621,440 | 1,182,654 | 197,260 | 2,691,770 | 1,379,914 |
| P = 274,860,982,273, singleton | 656,144 | 1,310,720 | 1,182,654 | 197,260 | 2,036,058 | 1,379,914 |

Two independent secret and sampling draws per arm gave the same object lengths. Across the three compact small-ring profiles the largest model residual error was `3.118686e-4` and largest model energy error was `1.895763e-4` under the existing `5e-4` gates. The corresponding worst errors from adding CKKS error to the exact prepared references were `2.517333e-5` and `3.008178e-5`. The no-P variant had the largest imaginary residual and energy components, `1.114294e-5` and `1.253680e-5`. No-P avoids auxiliary ModDown and increases the retained decomposition rows. The small-P singleton control absorbs its packet benefit at the expense of higher exposed modulus. [Pinned gadget product](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) · [All complex slot words and key caps](../../benchmarks/batch-263-paired-head-raw.json)

The ordinary exposure differs. The largest public key bases are approximately 161 log₂ units at N16,384 for B254, and 108, 124, or 146 at N4,096 in the three layout arms. The iid-ternary ordinary-LWE guideline table lists 108 classical and 101 quantum at N4,096 for category 128 and nominal σ near 3.19. The no-P profile is near the classical screening limit. The two small-P profiles exceed it. The key cycles and basis-dependent seeded distributions remain separate obligations. Each arm exposes its native relinearization and rotated-secret relationships as recorded in the receipts. Exact algebra and a sampled precision gate do not establish same security or a uniform complex error bound. [Security Guidelines, Table 4.2](https://eprint.iacr.org/2024/463.pdf#page=10)

## Decision and reproduction

Compare two paired-head shards and two separately evaluated 16-query B254 cuts at the same N8,192, Q/P and realized union key bank next. The 16-query control can pack its real offsets and replies across complex channels. The comparison must charge those operations and count whichever real continuation layouts each uses. This distinguishes the operation schedule from the favorable smaller-ring and duplication changes in B263. For a future encrypted matrix–vector workload with no prepared ingress, use the hoisted slot-native CKKS control in Lee–Hanrot–Jeon's Algorithm 5 and the rectangular version in Appendix A.2 rather than a direct-diagonal reference. Its full encrypted input contract is separate from this already prepared multiplication. [Lee–Hanrot–Jeon](https://opencryptology.org/2026/3066.pdf)

The frozen specification is `921318b70633e56d06d50e9445a5c5307d6adc18`. The executable compiled `367135fcf3033c95268598bea0efbd9e5d65fc6b` under ordinary CPU lease `426886fe-aa3f-4665-b2af-a63d127d1edf`, Go `1.25.2`, macOS ARM64 and Lattigo `v6.2.0`. Executable SHA-256 `fd4098e9b906c4d9f1729aa0c15eeb0d9e4e745a7f552f74e7063ca1fe574ad3`. The recorded run and archived replay cover both native tests and integer/complex verification. [Correctness log](../../benchmarks/batch-263-paired-head-native.log)

```sh
python3.12 -B -m experiments.replay_b263_paired_head \
  --raw benchmarks/batch-263-paired-head-raw.json \
  --control benchmarks/batch-263-paired-head-b254-control.json

export MOLLU_B263_ROOT="$PWD"
export MOLLU_B263_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B263_OUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b263-paired-head --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 128 --wait-seconds 45 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B263_OUT/fixture.json"
    export MOLLU_B263_FIXTURE="$MOLLU_B263_OUT/fixture.json"
    export MOLLU_B263_B170="$MOLLU_B263_ROOT/benchmarks/batch-170-residual-rms-fixture.json"
    cd "$MOLLU_B263_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B263_OUT/quantized.test"
    export MOLLU_B263_RECEIPT="$MOLLU_B263_OUT/small-ring.json"
    export MOLLU_B254_RECEIPT="$MOLLU_B263_OUT/b254-control.json"
    export MOLLU_B254_FIXTURE="$MOLLU_B263_FIXTURE"
    export MOLLU_B254_B170="$MOLLU_B263_B170"
    export MOLLU_B254_SOURCE="$MOLLU_B263_SOURCE"
    "$MOLLU_B263_OUT/quantized.test" -test.run "^TestBatch(254NativeFourKeyFold|263SmallRingPairedHeads)$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.replay_b263_paired_head --raw "$MOLLU_B263_OUT/small-ring.json" \
  --control "$MOLLU_B263_OUT/b254-control.json" --binary "$MOLLU_B263_OUT/quantized.test"
```
