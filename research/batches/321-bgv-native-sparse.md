# Batch 321 · True X² ingress qualifies the N8192 BGV control

One transparent and all four fresh masked draws pass the exact classifier
and encrypted-square contract with a degree-4096 message ring. The physical
ciphertexts and tensors still use the degree-8192 B316 basis. All 4,096
logical contrast and square outputs agree in each draw, and all three
frames still total **23,563,360 B**. This qualifies smaller client message
transforms as a scheduling option. Their latency remains open.
[Frozen contract](321-bgv-native-sparse-spec.md) ·
[Native phases](../../benchmarks/batch-321-bgv-native-sparse-raw.json.gz) ·
[Canonical replay](../../benchmarks/batch-321-bgv-native-sparse-replay.json)

## Ciphertext and message representations

The encoder embeds a degree-4096 message by `Y = X²`. Decryption still
evaluates the full degree-8192 phase under the ambient secret. The trusted
decoder averages each pair of ciphertext-modulus roots belonging to the
same Y root, then decodes the small field message at root 62093 modulo
`T = 147457`. The old B316 clear layout copies an entire native batching
row to the other row. True X² ingress repeats each half within its own
row. For example, ambient positions 0 and 2048 map to logical query 0,
while ambient positions 4096 and 6144 map to logical query 2048. The replay
enumerates two ambient roots per logical query and checks exact plaintext
field values and pair averages in that order. [B320 chart and obstruction](320-bgv-even-chart-scout.md)

Both pipelines provision the ordered Q basis `[1125899906826241,
4773235761119233, 33538049, 33292289]`. The same two ordinary divisions,
tagged contrast and degree-eight square precede release. The request has
64 full-degree masked ciphertexts in each fresh draw, and the server
response contains ten degree-four Q0 scores and a degree-eight Q1 square.
P and evaluation keys remain empty. The smaller message ring changes
ingress and trusted release. It leaves the ambient secret, server tensor
arithmetic and physical frame lengths at their B316 geometry.
[B316 full-message control](316-bgv-sized-keep.md)

## Exact phase and release replay

The checked arrays contain 8,192 signed T-normalized contrast and square
words each, with active modulus `5374185698703825977995014193153`.
The replay squares the full contrast over integer negacyclic coefficients
and checks every return word after centered reduction. It separates even
and odd wraps before decoding. For `U(X) = A(Y) + X B(Y)`, the even
square is `A² + YB²`. The mixed even–odd term stays in the odd part.
The replay computes the odd–odd contribution separately and checks the
combined 4,096 even words. Agreement with the native field and recovered
integer digests follows from decoding those exact words at 62093.

| Draw | Maximum unreduced square word | Wraps even / odd | Wrong logical field / integer slots |
| --- | ---: | ---: | ---: |
| Transparent mixed | 2026227704923 | 0 / 0 | 0 / 0 |
| B303 synthetic | 307341072278788559748495608980 | 0 / 0 | 0 / 0 |
| B301 mixed 0 | 489487377327978692920235430155 | 0 / 0 | 0 / 0 |
| B301 mixed 1 | 302805044863577068405871280552 | 0 / 0 | 0 / 0 |
| B316 disjoint synthetic | 458480995189906268023291435842 | 0 / 0 | 0 / 0 |

Every masked contrast and square has 4,096 nonzero signed odd words, all
divisible by T on these samples. The odd–odd contribution is present in
the signed even square and vanishes modulo T in the captured draws. The
largest absolute square word is about 18.22% of the retained radius. This
sampled margin gives no bound on future masks or the narrower B315 basis.
The native counters also pass all hidden and original-score gates. The
archived phase vectors support independent full verification of the
contrast and square, while the earlier gates are recorded native checks.

| Actual tight frame | Bytes |
| --- | ---: |
| Request | 20,054,048 |
| Original scores | 2,560,032 |
| Live square | 949,280 |
| Total | 23,563,360 |

The B320 geometry halves the transform length in client message conversion
and adds full-array support writes and root-pair averaging. The next
comparison should charge those costs and reuse the strongest dense
B316 release when testing how much setup and message conversion time B321
saves. Peak memory, timed performance and matched security remain open.

## Reproduction

The captured native run used source `3142d5a1dc7fb35f7b68d17b483554849e22c9ec`,
Go 1.25.2 and Darwin arm64 with GOMAXPROCS=1, GOGC=100 and
GOMEMLIMIT=3000MiB. The original binary SHA-256 is
`6f68c7eed508641981fe36b218fb7ae136deef1ac272c87913bb7996ac543d8c`.
The uncompressed raw SHA-256 is
`85f20e49706ab923cc7ea270874e8f519767156aaab1163ffb0ad3dd25e03321`.
The public fresh rows use `mollu/b316/fresh/v1`. The archived phases
are trusted diagnostics for public fixtures and discarded keys.
[Native log](../../benchmarks/batch-321-bgv-native-sparse.log)

```sh
python3.12 -B -S -m experiments.replay_b321_bgv_native_sparse --verify
```

A new native run uses fresh entropy and an unused absolute output path in
an isolated checkout at the compiled source revision.

```sh
check=$(mktemp -d "$PWD/.check/b321.XXXXXX")
revision=$(git rev-parse HEAD)
test "$revision" = 3142d5a1dc7fb35f7b68d17b483554849e22c9ec
python3.12 -B tools/research_resources.py run --owner b321-native-sparse \
  --kind verification --cpu 1 --ram-mib 3400 --scratch-path "$check" -- \
  bash -euo pipefail -c 'go -C experiments/quantized test -mod=readonly -c -p=1 -o "$1/quantized.test" .
cd experiments/quantized
env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB MOLLU_B321_SOURCE="$2" MOLLU_B321_OUT="$1/native.json" \
  "$1/quantized.test" -test.v -test.count=1 -test.run "^TestBatch321BGVNativeSparse$"' bash "$check" "$revision"
```
