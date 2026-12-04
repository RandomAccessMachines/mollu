# Independent review of Batch 263

I reviewed the protocol at `921318b70633e56d06d50e9445a5c5307d6adc18` and the Go driver at the recorded compiled revision `367135fcf3033c95268598bea0efbd9e5d65fc6b`. The accuracy-only receipts used Darwin ARM64, Go 1.25.2, Lattigo v6.2.0, and two fresh draws per arm under lease `426886fe-aa3f-4665-b2af-a63d127d1edf`. My independent replay used Python 3.12.10 with no other numerical libraries. I checked the source, replayed the saved clear and decoded data, and verified the local executable hash. Native frames were checked through the Go round trip at collection. The archive exposes their hashes, lengths, and decoded outputs.

## Phase and numerical correspondence

For each feature in each query, I computed the eight integer gain–difference products separately, added the shifted mean and skip integers once, and recovered B219's F46 digest `75ec025613aaf18e4a97b2d95d82a3b34ad5ce52c48c3dd2ec057b21d1551b78`. Complex pairs `(g_j+i g_{j+4})(d_j-i d_{j+4})` give exactly those two head products in their real parts. The Go driver sums all four degree-two coefficient vectors at one scale under the same key before relinearizing. The offset is added once. I checked the phase identity on 108 independently generated finite negacyclic examples over degrees 4, 8, and 16 with nonzero masks and wrapped products. Fold-origin counting gave each offset `32i` for `0 ≤ i < 64` multiplicity one modulo 2,048. The phase argument concerns the ideal product and coefficient sum. Native encoding, relinearization, conjugation, and rescale remain sampled checks. [B263 frozen protocol](../batches/263-sharded-ckks-rms-spec.md)

I joined B219 and B170 by the tokens and exact skip fixture values, rederived the energy relation, decoded the stored binary64 real and imaginary components, and compared squared complex errors with the exact rational `1/(2000²)` gate. All 57,344 selected-arm physical output samples pass, and the two additional B254 direct-energy states pass. All energies have real part in `(-1,1)`. Both replies have degree one and batched NTT non-Montgomery metadata. The residual is at Q1 and `2^51`. The hexadecimal energy scale agrees with the 128-bit approximation to `7·2^102 / Q1` at Q0. For N=4,096, the two draws of the P=274860982273 arm have worst model residual and energy errors of `3.118686e-4` and `1.895763e-4`. The other N=4,096 arms also pass. The exact replay compares represented model constants and the specified ideal chart with finite decrypted samples.

## Serialized bytes and release scope

I reconstructed each row count and each native length from the pinned serializer's vector and matrix lengths, scale metadata, optional Galois fields, and 32-byte evaluation-key seed. The candidate has nine request frames and six compressed evaluation keys; the B254 compact control has three request frames and eight selected keys. Each has two reply frames. The native key trace records two relinearizations and nine Galois accesses for each N=4,096 arm. The B254 selected energy path uses eleven Galois accesses including its two head-panel rotations. The selected B254 packet excludes separately issued direct-fold-only keys. These counts are serialized objects and allocated coefficient geometry. No process residency or network transport was measured. [Lattigo v6.2.0 key serializer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keys.go), [B254 compact control](../batches/254-native-four-key-fold.md)

| Arm | First native packet | Recurrent native packet | Native seeded keys | Expanded key coefficients |
| --- | ---: | ---: | ---: | ---: |
| B254 compact N=16,384 | 6,556,390 B | 2,360,950 B | 4,195,440 B | 8,388,608 B |
| N=4,096, empty P, radix 16 | 2,954,362 B | 1,379,914 B | 1,574,448 B | 3,145,728 B |
| N=4,096, P=65537, radix 28 | 2,691,770 B | 1,379,914 B | 1,311,856 B | 2,621,440 B |
| N=4,096, P=274860982273, singleton | 2,036,058 B | 1,379,914 B | 656,144 B | 1,310,720 B |

The singleton arm provides the smallest observed packet at its own exposure. Its first packet is 68.95% smaller and its recurrent packet 41.55% smaller than this B254 control. Both low-P arms beat no-P on first-packet bytes. Smaller P and lower row count change different aspects of the transcript. A successor at N=4,096 receives 2,048 physical slots, while B254 receives 8,192 with replicated head panels. The logical values are comparable on the fixed 32-query workload. A consumer requiring the original full-ring representation needs a conversion whose cost is absent. Neither online timing nor full encrypted inference has been established.

The N=4,096 maximum modulus exposures are approximately 108, 124.000022, and 145.999911 bits. The N=16,384 control is approximately 161 bits. The shared Q chain, uniform ternary secrets, and truncated Gaussian errors do not give matched concrete security across those dimensions and bases. The published evaluation objects also expose same-secret relinearization and conjugation/rotation relations under seeded compression. An ordinary-LWE screen and joint evaluation-key analysis remain separate tasks. The arithmetic uses existing CKKS packing and the previously credited compact feature fold. The evidence supports layout-specific packet savings on this cut and motivates a same-ring comparison that costs every shard and any next conversion. [CKKS](https://eprint.iacr.org/2016/421), [Hu et al., Algorithm 3](https://opencryptology.org/2023/1407/versions/20260428T172000Z.pdf#page=19)

## Evidence identifiers

| Native receipt | SHA-256 |
| --- | --- |
| B263 arm observations | `cf16c6ed34797d1b89ba73213ec5cd0f4e62ac720ac608e8ab751893bfa846cf` |
| B254 control observations | `cd65a25e341e67de8c332b24ee612655f5b1958fe1fca8bdec64db77b40c6fc9` |
| Joined B219 fixture | `17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0` |
| Compiled test binary | `fd4098e9b906c4d9f1729aa0c15eeb0d9e4e745a7f552f74e7063ca1fe574ad3` |

The fresh-raw replay command passed using the retained build hash.

```sh
raw=.check/b263-native/attempt-1
python3.12 -B -m experiments.replay_b263_paired_head \
  --raw "$raw/small-ring.json" --control "$raw/b254-control.json" \
  --binary "$raw/quantized.test"
```

I accept the scoped numerical and byte results for the prepared workload. The N=4,096 continuation interface and security conditions remain necessary. Verification in this review comprised source inspection and Python replay of existing native receipts.
