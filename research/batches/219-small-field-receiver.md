# Batch 219 · Native four-field receiver passes the encrypted skip

Both prepared B217 receivers recovered **2,048 of 2,048** factored projection features in each of two fresh key draws. The four-field receiver also recovered every feature after adding the actual encrypted B170 model skip. The three-field receiver produced the correct residual in every field and failed centered CRT at the **17** features predicted by the capacity preflight. Retain both projection receivers and carry forward the four-field profile for this native successor. [Frozen protocol](219-small-field-receiver-spec.md) · [Native observations](../../benchmarks/batch-219-small-field-receiver-raw.json) · [Exact replay](../../benchmarks/batch-219-small-field-receiver-replay.json)

## Receiver and control

The 32 occupied B216 queries use B132 values, B211 nominal gains, and B170's aligned skip rounded to F13. For degree `512b`, the split subring `Y=X^512` carries `b` queries, with gains at exponent `h` and F13 differences at `8f+7−h`. The eight head products and the native mean feed the selected polynomials at `8f+7` modulo 512. The high and fine channels each have scale one in the BGV metadata and represent separate F30 and F46 numerators. For each field and panel one actual `QP` value ciphertext is reused by both channels. The native high-basis gain and mean have the `P` signal multiplier before noise is sampled. All three ciphertext components are lowered after the product. One native low-basis relinearization key is shared across fields and panels within each draw. The code checks both realized `[q,P]` secret limbs against the low secret and uses that same key material. Fresh independent native signed ternary Hamming-32 secrets and stock Gaussian errors were sampled. The archived signs are counts from these disposable trials. [Head-fold construction](216-query-crt-head-fold.md) · [Delayed coefficient lowering](214-delayed-coefficient-fold.md) · [Running receiver](../../experiments/quantized/stories_b219_small_field_receiver_test.go)

The exact sampled correspondence checked 1,376,256 centered component quotients, 57,344 pairs of selected pre- and post-lowering phase identities, 28,672 selected skip phase checks, and 1,146,880 unsigned ambient words across all runs. The physical polynomial sizes are 16,384 and 8,192. The native RingT degrees per ascending field are `[32,128,32,32]` and `[64,32,32]`. Signed decoding writes exactly those prefixes and leaves each later sentinel untouched. Unsigned nonbatched decoding reads all physical coefficients. The query roots and selected coefficient digests were reconstructed independently of the BGV slot map from the original roster. The largest selected decoder arguments observed through the successor were 18,681,966 and 101,901,927, below the Q0 half-width 43,980,554,240. The peak local corrections after tensor lowering were 52 and 57 raw phase units. The peak measured relin residual was 7 in both profiles. Actual stock input errors reached 16 and 18 units, with prepared high-gain noise suppressed by the final P-lowering step. These are sampled errors from native issuance. Earlier producer error inside `P(t⁻¹J+E)` does not share that suppression. [Sampled stage evidence](../../benchmarks/batch-219-small-field-receiver-replay.json) · [B217 simultaneous unit box](217-small-field-occupancy.md)

## Encrypted successor and CRT failure

Each successor uses a separate native encryption of the B170 model skip input in the same layout. Its F13 integers are promoted by `2^17` and added at Q0 directly to the evaluated high ciphertext. The fine ciphertext carries through. The high result is computed through that addition. The trusted CRT readout for the four-field path gives a maximum absolute real residual error `3.055079e-4` under the original `5e-4` contract. The common projection error is `3.127031e-4`. For the three-field path the CRT product is 2,246,524,801, with centered capacity 1,123,262,400. At `(259,421)`, feature 38, the high numerator `1,159,180,169` becomes `−1,087,344,632`. Both fresh draws reproduce that witness and the other 16 aliases. The largest real residual error is 2.092425. The field-level phase checks pass before this failure. [All alias witnesses](../../benchmarks/batch-219-small-field-receiver-raw.json)

Trusted unsigned decode and CRT inspect all physical coefficients. The executed external successor is the encrypted same-field skip addition. Protected extraction of only the selected coefficients, encrypted CRT or conversion to CKKS, and a subsequent nonlinear layer remain open. The protected F40 gain producer still must issue actual compatible phases. Its extra cost and key exposure have no allowance inferred from the loaded receiver key. Joint transcript security also remains open. [B217 discovery boundary](217-small-field-occupancy.md)

## Charged boundary

| One 32-query packet | Four fields, N=16,384 | Three fields over two panels, N=8,192 | Paid B168 shared P47 |
| --- | ---: | ---: | ---: |
| Actual serialized evaluation keys | 524,384 B | 262,240 B | 64,493,158 B |
| Actual input wire at declared boundary | 8,393,952 B | 6,299,472 B | 7,866,310 B |
| Additional encrypted skip input wire | 1,049,848 B | 788,340 B | outside boundary |
| Actual output wire for both factored channels or B168 reply | 2,099,696 B | 1,576,680 B | 262,462 B |
| High-basis ciphertext tensors | 8 | 12 | separate CKKS circuit |
| Explicit component ModDowns before BGV relin | 24 | 36 | separate CKKS circuit |
| Native one-row relinearizations | 8 | 12 | separate CKKS circuit |
| Modeled Q or P limb transforms in the receiver | 104 | 156 | unmatched |
| Tensor coefficient positions per limb | 131,072 | 98,304 | unmatched |

The prepared request counts two gain objects, one reused value and one mean per field and panel. A server-owned protected gain would change that ingress accounting. An ordinary NTT tensor uses pointwise work on both limbs. The independent source count charges one inverse P and one forward Q transform for each of the three explicit ModDowns. Stock one-row relin charges three decomposition transforms and four transforms across its two ModDowns. Issuance, diagnostic decryption and trusted query evaluation are outside this receiver transform count. The conservative explicit ciphertext-object capacity for one serial high field branch is 27 full limb arrays, or 3,538,944 B and 1,769,472 B, counting its inputs, intermediate degree-two ciphertexts, two degree-one outputs and skip. One active native ModDown borrows two more arrays, or 262,144 B and 131,072 B. These bounds concern listed objects. They leave allocator retention, evaluator pools, secret materials and verification scratch separate. The prepared BGV receiver and B168's complete encrypted-projection boundary charge different operations. No measured runtime, host RSS, or equivalent security comparison follows. [B168 wire and measured workload](168-shared-weighted.md) · [Pinned basis extender](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/basis_extension.go)

The tested branch retains the reversed coefficient-block dot of Cheetah and B214's final three-component lowering. Its new evidence is native occupancy through the actual model skip and a capacity rejection that survives exact field execution. Revisit the smaller receiver only under a new profile. Independent analysis identifies the 16-query `t≡1 mod32` tuple `(1249,1409,1601)` with centered capacity 1,408,752,720, above the guarded high+skip magnitude 1,376,143,664. It retains the same largest field and panel count. This tuple remains a separate exact proposal. The decisive practical gate is the complete protected gain and surviving encrypted output path with all paid conversions. [Cheetah coefficient packing](https://eprint.iacr.org/2022/207.pdf#page=6) · [B217 prior exact result](217-small-field-occupancy.md)

## Reproduction

Frozen `7ffe6aa`, compiled source `aae26e9b1372d61ad4996352947ca72ffa0f3092`, fixture SHA-256 `17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0`, executable SHA-256 `f669f875dc3bac6a0b03089133d36981cc94e3b64e16a309a741d2bea567c3b5`, native raw SHA-256 `e1a90c0c57818e8488f9af4c5afa747639d961dfc37b8bdf47b8cfc0bda0772c`. Executed once through the ordinary two-CPU verification lease `42d9a21b-65a4-4041-b057-5fb69976e1cb` on Apple M1 Max macOS 27.2.1 ARM64 with Go 1.25.2, Lattigo v6.2.0 and CPython 3.12.10 for the exact oracle. The independent reviewer replayed all field and CRT digests, counts, wire sizes and source pins. Fresh draws in a repeated correctness campaign have different ciphertext hashes. [Native Go completion](../../benchmarks/batch-219-small-field-receiver.log)

```sh
python3.12 -B -m experiments.replay_b219_small_field_receiver \
  | diff - benchmarks/batch-219-small-field-receiver-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
source="$(git rev-parse HEAD)"
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$scratch/input.json"
python3 tools/research_resources.py run --owner b219-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly -c -o "$scratch/quantized.test"
cd "$lab/experiments/quantized"
python3 "$lab/tools/research_resources.py" run --owner b219-verify --kind verification \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B219_SOURCE="$source" MOLLU_B219_FIXTURE="$scratch/input.json" MOLLU_B219_RECEIPT="$scratch/native.json" \
  "$scratch/quantized.test" -test.run '^TestBatch219SmallFieldReceiver$' -test.v -test.count=1
```
