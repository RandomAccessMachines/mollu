# Batch 228 · One fused Trace repairs the value vector

The one-draw same-key comparison passed all 64 real head-value words and all 448 padded coefficients when the corrected gain was projected. Fusing the gain and carry before projection used nine Galois actions. Projecting them separately used eighteen with the identical key bank. Applying the B227 scalar order to the vector produced 64 active and 447 padded wrong residues despite zero decoder wraps. The fused order is accepted for this one native head vector. The complete serial deployment remains over the B168 key budget. [Frozen scope](228-fused-constant-projection-spec.md) · [Raw paired record](../../benchmarks/batch-228-fused-constant-projection-raw.json)

## Inputs and projected phase

The fresh protected F40 donor selected guarded address 5,760 for `(259,421)`, head zero, in field 193. Its rounded signed carry address was 70 and its carry was one. The same four-strand rotor produced the raw carry for all protected arms using 4,096 signed external products. All four native strand tables decoded exactly. The quotient independently matched 1,024 centered component divisions and 512 phase divisions. Its selected integer numerator was `J−k=−87` for centered chart code `J=−86`. The raw carry's selected scaled argument was 7,914 and decoded to one.

The native value was the actual 64-feature F13 difference from B132, from −1,613 through 2,175, with signed L1 norm 47,584. It was issued as one qP ciphertext with all remaining polynomial positions zero in the ideal value. Each arm used the same realized q limb. The native decryptions matched on all 512 value phase coordinates across the prefix restriction. The value retains dense noise, including in the padded part. The donor helper's separate scalar value was unused setup material. [B132 pinned inputs](../../benchmarks/batch-132-terminal-packed-attention-fixture.json) · [B227 quotient](227-native-direct-carry.md)

For the unprojected canonical quotient `A` and raw signed carry `K`, the coefficient-zero phase of `A+K` has the desired message `J`. The remaining coefficients encode other signals. `Trace(A+K)` selects the coefficient-zero ideal phase for the scalar-vector multiply. `Trace(A)+Trace(K)` has the same ideal constant and uses the same nine compatible Galois keys. Its actual switching errors can differ from the fused ordering. The resulting ciphertext hashes differed, and the selected canonical gain error was 274 phase units in the fused arm and 300 in the separate arm. This is one observation of noise, with no domination claim. [B228 executable driver](../../experiments/quantized/stories_b228_fused_projection_test.go)

## Exact native vector check

For each arm, use the complete integer gain argument `A_i` and realized value argument `D_j+tη_D[j]`. The reference computes the signed negacyclic convolution at every output, centers the result at q and reduces modulo t. After relinearization it adds the measured native phase delta in the same units. The separate Python replay recomputes all 2,048 product coefficients using the archived vectors. It checks all 512 relin adjustments and both decoded fields for each arm.

| Gain construction | Trace actions | Gain mismatches | Active output mismatches before / after relin | Padded mismatches before / after relin | q wraps before / after relin |
|---|---:|---:|---:|---:|---:|
| `A+Trace(K)` | 9 | 394 | 64 / 64 | 447 / 447 | 0 / 0 |
| `Trace(A)+Trace(K)` | 18 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| `Trace(A+K)` | 9 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Prepared canonical constant | 0 | 0 | 0 / 0 | 0 / 0 | 0 / 0 |

The first output decoded to 32 with the scalar order and to the expected 58 with the two projected orders and the prepared reference. Thus the scalar-order vector failure is an off-constant message error even at the first output, rather than a modulus wrap. Its previous B227 contract concerned a constant ideal value. The maximum absolute weighted decoder argument after relin was 274,259,562 for fused, 275,944,259 for separate and 34,175,282 for prepared. These arguments are below the Q0 half-width of 43,980,554,240. The independent review rederived the pinned vector and all archived products and residues. [Native record](../../benchmarks/batch-228-fused-constant-projection-raw.json) · [Replay](../../experiments/replay_b228_fused_projection.py)

The two realized projected gains also admit a conditional no-wrap bound for other values. Hold the archived integer gain argument `G` fixed. Assume per-coefficient value phase error at most 19 and q/P relinearization phase error at most 16. The latter local bound uses the one-row phase law, an unsigned digit bounded by `q−1`, row error at most 19 and two centered remainders under the signed weight-32 receiver. Exact division then bounds its coefficient error by `floor((512(q−1)·19+33(P−1)/2)/P)=16`. The pinned-D ceiling is `||G·D||∞ + t·19||G||₁+t·16` with negacyclic multiplication. To cover any signed vector supported on the first 64 coefficients with magnitudes at most 2,175, replace the first term by 2,175 times the largest 64-position cyclic absolute sum of `G`.

| Fixed observed gain | Pinned-D ceiling | Any signed 64-word D at magnitude ≤2,175 |
|---|---:|---:|
| Fused Trace | 3,247,294,003 | 3,454,731,426 |
| Separate Trace | 4,514,760,848 | 4,777,933,862 |

All four bounds fit Q0. The replay checks the integer ceilings from the native gain arrays. This bound varies the value and the stated local errors while keeping the actual projected gain fixed. It does not cover fresh rotor and gain draws or establish the stated primitive phase law for all Go executions. [Exact fixed-gain replay](../../experiments/replay_b228_fused_projection.py)

## Work, memory and limits

The gain and carry need one traversal together or two separately. Both use the same key-material identities, the same value tensor and the same final relinearization. The 37,838,752 B donor, 33,751,040 B signed carry bank and 148,464 B nine-key Trace set give 71,738,256 B actual serialized material, already 7,245,098 B above B168's measured full-pipeline bank. This is key wire size. The native diagnostic recorded one fused Trace at 0.327 ms process CPU and the separate Trace calls at 0.319 and 0.333 ms. The same draw spent 1,456.356 ms in protected donor rotation and 157.141 ms in the additional direct-carry rotor, before other work. These observations explain the work boundary and carry no end-to-end latency ranking, peak-memory or matched security claim. [B168 paid workload](168-shared-weighted.md)

This exact ordering improves an already paid constant projection of one head. It uses ordinary linearity of the ideal Trace and existing native automorphism keys. One draw gives sampled whole-vector correctness for a single input. It does not establish a packed multi-query precision certificate. The next gate is a shared protected producer for several independent addresses, with aligned carry errors and a placed correction at each output the packed receiver consumes. The successful scalar/vector correction leaves both protected packing and a complete projected attention pipeline outside this run.

## Reproduction

The retained binary was compiled from `f3fe4f395e95c17f7c7740fd657b5465a7af6e79` on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0. The existing direct-carry geometry checks and one fresh native comparison executed successfully under an ordinary two-CPU allocator slot. The exact replay ran with CPython 3.12.10. Fixture construction is deterministic and cryptographic sampling is fresh. The exact archive validator replays the recorded draw without issuing new keys.

```sh
python3.12 -B -m experiments.replay_b228_fused_projection --verify
out=$(mktemp -d)
lab=$PWD
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
GOMAXPROCS=2 go -C experiments/quantized test -p=2 -c -o "$out/native.test"
"$out/native.test" -test.run '^TestBatch227DirectCarryGeometry$' -test.count=1 -test.v
src=$(git rev-parse HEAD)
(cd experiments/quantized && env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B228_SOURCE="$src" MOLLU_B228_FIXTURE="$out/fixture.json" \
  MOLLU_B228_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B228_VALUES="$lab/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B228_RECEIPT="$out/native.json" \
  "$out/native.test" -test.run '^TestBatch228FusedConstantProjection$' -test.count=1 -test.v)
```
