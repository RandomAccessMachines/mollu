# Independent review of Batch 171

The shared-power projection met the frozen diagnostic decision rule through the common encrypted residual and RMSNorm successor. It was faster in all four key blocks and the median paired process CPU ratio was `0.91186723`, an 8.81% reduction. It reduced serialized key bytes by 29,886,432. The tuned composed B170 computation is the comparison, including its full projection and the same six-level successor.

## Pairing and scope

I reviewed worker `ff9e111bafd724e38cd791d45566c34235e934db` and the offset change at `13fecc889a6b15e83e44bde626b5e8f95b1b0f93`. The tuned B170 source snapshot hashes to the B170 receipt. The B171 suffix from the residual add through the final rescale is byte-identical to the B170 snapshot. Both arms use the same `Q6` degree-one projection at scale `2^34`, its actual encrypted result, the same P15 function, the same gamma contract, and the same final `Q0` scale `2^34`. The full profile exactly matches tuned B170's 15 Q limbs and one P prime. The candidate removes only Q14. The recorded QP logarithms are about 569.221 and 535.220 bits, with joint security unresolved for both profiles.

In each block the same secret generates both banks. The six common records have identical serialized digests. These are three terminal rotations at Q6, conjugation at Q6, and two additional energy rotations at Q5. The warmup and occupied packet each share their exact realized, immutable skip ciphertext between arms. The relin key and the three high-cap rotations differ by arm, as required by their caps. These rotations also serve the low-level energy fold. The trace confirms their suffix calls at Q5. Each arm separately issues its Q/K/value ciphertexts from the same fixture and uses its own active key bank. The worker uses a shared process, a fresh evaluator per arm, and a GC before setup. Its reported byte geometry describes serialized keys and coefficient payload.

The pilot and diagnostic receipts match all 106 package source hashes and the same binary digest `8ad2100e42ef7f314057d476c92f83d7877cbbc09f0f17b8b25ae39aafdd7326`. Their artifact digests are `16966a58453b28bc7c7a618fa9363dff97c248da0dcaa59cd4a2b2bad7636863` and `4bddb2d5b28dd41fd5e07df595a14af69927b35370c4fe4374e9c12c551b3b52`. The approved CPU observations come from the four blocks in composed-first, shared-first, composed-first, shared-first order. The pilot supplies separate correctness evidence. The log records exclusive cooperating lease `32f69652-dc7e-475b-b1dc-a8c73564f162`. The coordinator records a 90-second Prune hold. The absence of a bound process observer keeps these timings diagnostic.

## Results

| Diagnostic complete workload | Composed | Explicit shared power |
| --- | ---: | ---: |
| Process CPU marginal median | 922.1095 ms | 838.7385 ms |
| Projection process CPU marginal median | 766.5745 ms | 683.8470 ms |
| Suffix process CPU marginal median | 154.7480 ms | 154.8915 ms |
| Serialized key bank | 308,829,518 B | 278,943,086 B |
| Key coefficient payload | 308,805,632 B | 278,921,216 B |
| Serialized request | 17,828,692 B | 17,566,532 B |
| Serialized reply | 262,462 B | 262,462 B |
| Online allocation-volume median | 121,476,116 B | 145,819,704 B |
| Worst projected component error | `2.98014e-4` | `3.01027e-4` |
| Worst fitted output complex error | `7.57405e-6` | `1.12784e-4` |
| Worst original model component error | `6.94168e-4` | `7.03737e-4` |
| Worst unused output magnitude | `5.79141e-6` | `6.13574e-6` |

The four candidate/control CPU ratios are `0.91331470`, `0.90708909`, `0.96841242`, and `0.91041976`. Their paired differences are −80.027, −85.932, −26.855, and −82.506 ms. The paired median difference is −81.2665 ms. Composed-first and shared-first ratio medians are `0.940864` and `0.908754`, with two key blocks per order. The third block still favors the shared arm and has the smallest difference. The composed packet has zero online GC cycles in that block and one in each of the other blocks. All four shared packets have one. The measured projection difference is −81.0735 ms by paired median. The corresponding suffix difference is +0.128 ms.

The one-P coefficient geometry at maximum level \(L\) is \(2N\cdot8(L+1)(L+2)\) per key. Moving relin from Q14 to Q13 saves 7,864,320 coefficient bytes. Moving three high-cap rotations from Q13 to Q12 saves another 22,020,096 coefficient bytes. The realized bank saves 9.68% in serialized size, including headers. The higher value caps give back two of the three Q/K limb savings in the request. The measured allocation volume increases 20.04%. Peak live memory and production security are separate open measurements. Complete ciphertext-product counts are 25 and 26, rescales 28 and 27, and additional explicit relinearizations 6 and 7. Both arms use 35 public coefficient operations, two public gamma multiplications, 11 rotations and one conjugation. The shared arm adds one integer scale lift.

All 20 pilot and diagnostic evaluations passed. Each packet checks 8,192 complex coordinates at gap, variance and inverse and 1,024 occupied complex output coordinates at the projection and final stages. Both arms retained the prescribed metadata and all checked errors were finite. Relative to its fitted reference the shared arm has higher sampled error, with margin under the same `5e-4` final complex gate. The actual original-model errors are under the same `2e-3` component gate. These checks support one pinned model cut on CPU. The exact complex energy and weight identities carry over from B170. Encoded accuracy, full execution correspondence and uniform complex precision remain separate obligations.

## Reproduction

The independent author-workspace checker read the existing receipts, executable, and source checkout to verify hashes, pairing, caps, suffix source, numerical gates, and paired statistics. The public gate `python3 -B -m experiments.replay_shared_rms` replays the archived observations. The native reproduction can be run from the integrated revision with fresh output paths and a coordinated CPU window. The original commands use Go 1.25.2 on macOS ARM64.

```sh
root="$PWD"
mkdir -p .check/b171-reproduction
cd experiments/quantized
GOMAXPROCS=2 go test -p=2 -c -o "$root/.check/b171-reproduction/quantized.test"
env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
  MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B154_FIXTURE="$root/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B170_FIXTURE="$root/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B171_MODE=diagnostic MOLLU_B171_RECEIPT="$root/.check/b171-reproduction/diagnostic.json" \
  "$root/.check/b171-reproduction/quantized.test" -test.run '^TestBatch171SharedRMS$' -test.v -test.count=1
```

[Protocol](../batches/171-shared-rms-pair.md) · [B170 exact and sampled successor evidence](batch-170-independent.md)
