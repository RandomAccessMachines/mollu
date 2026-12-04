# B307 · The unchanged masked BGV square fails at Q0

All four native draws reproduced the original hidden state, the ten
original scores and the restored score contrast exactly. Squaring
that contrast at the existing Q0 produced **4,096 wrong field
residues out of 4,096 in each draw**. The exact integer product
reproduces every ciphertext phase modulo Q0. Every coefficient's
physical modulus-wrap quotient is nonzero modulo T. This closes the
unchanged degree-eight Q0 square even though the preceding encrypted
classifier and contrast both pass. The trusted canonical-root output
is also wrong on all 16,384 tested positions.
[Frozen specification](307-masked-score-square-spec.md) ·
[Native receipt](../../benchmarks/batch-307-masked-score-square-raw.json) ·
[Exact replay](../../benchmarks/batch-307-masked-score-square-replay.json) ·
[Independent signed-convolution and field replay](../reviews/batch-307-independent.md)

## Executed workload

The test ran the original B306 BGV arm on the 4,096 fixed B301
queries with four new client secrets and masks. The N4096 standard
negacyclic ring, Q=(1125899906826241, 33538049, 33292289), T=147457,
empty P, native samplers, both drops, and actual 64-column request
and ten-column reply were retained. The request and reply measured
6,553,632 and 1,280,032 tight in-process bytes respectively. The
evaluator branched from the two live degree-four Q0 ciphertexts
before any trusted decoding. All original words and metadata
survived their frame round trips. The test checked the prior
hidden and final field gates on all 163,840 values at each stage
and checked zero centered lowering wraps on both inherited drops.
[Native driver](../../experiments/quantized/two_stage_b307_native_contrast_test.go) ·
[B306 unchanged predecessor](306-recentered-dense-client.md)

The public center difference is −17648 at the existing scale tag
118303. The centered T-scaled constant is +32319, added to the body
as Q0 residue 75644359894258. The ordinary tensor follows the
existing BGV T-weighted component product. It leaves the result
at degree eight and level zero with scale tag 13568. The Go audit
verified the independently summed NTT component recurrence at
147,456 output coordinates across the four draws. Decryption,
coefficient diagnostics and the root table were confined to the
trusted test side. The archive contains the centered diagnostic
phases under discarded keys on public fixed fixtures. It exposes
no key words, ciphertext components or ciphertext packets.
[Tensor, metadata and decoder checks](../../experiments/quantized/two_stage_b307_native_contrast_test.go)

## Exact failure attribution

| Draw | Maximum `abs(U)` | Maximum absolute unreduced square coefficient | Wrap coefficients off coset | Wrong field slots | Residues with no canonical root | Wrong trusted integer squares |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 7,890,382,832,696 | 9.3638395e27 | 4,096 | 4,096 | 2,057 | 4,096 |
| 1 | 8,573,998,995,040 | 9.9184196e27 | 4,096 | 4,096 | 1,994 | 4,096 |
| 2 | 6,411,096,088,808 | 5.5411152e27 | 4,096 | 4,096 | 2,059 | 4,096 |
| 3 | 8,901,030,227,794 | 1.3702481e28 | 4,096 | 4,096 | 2,038 | 4,096 |

The exact replay computes the signed integer negacyclic square of
`U = center_Q(T·phase)` before Q0 reduction. It confirms
`V = center_Q(U²)` at all 16,384 coefficients, then verifies
the field effect of each quotient `w = (U²−V)/Q0`. The
unreduced product decodes to the expected field square on all
slots in every draw. Subtracting the term `Q0·w` and using the
actual square tag reproduces the observed errors. Because
Q0 is a unit modulo T and all plaintext slots are decoded, a
nonzero quotient modulo T changes the field polynomial. The
actual tensor recurrence and modular square agree with the exact
arithmetic. The failure is centered Q0 reduction of the large
masked contrast square.
[Standalone integer and field replay](../../experiments/replay_b307_native_contrast.py) ·
[Existing centered-decode theorem](../../Mollu/BGVDecode.lean)

For draw 0 coefficient zero the unreduced square is
`−5846507659417458666960602030` and the centered native word
is `409645641371432`. The quotient is `−5192741933782`,
with residue `115947 mod T`. The exact replay checks this
coefficient separately by a signed dot product. In slot zero the
incoming contrast is 259 and its square should give residue
67081. The square instead decodes to −39020, and this residue's
canonical root decodes to the wrong integer square 672364900.
Each draw has its first wrong coefficient and field slot at index
zero. The other three slot-zero field outputs are 30776, −65763
and −68507. Their expected residue is the same 67081.
[Exact per-draw witnesses](../../benchmarks/batch-307-masked-score-square-replay.json)

The canonical root identity remains valid for the fixed margin
aperture. This experiment supplies corrupted residues at that
interface. Even the slots whose observed residues have a canonical
root recover the wrong integer. The scoped zero-mask pass in the
scout also remains valid. It does not predict masked headroom:
the transparent pre-square peak was 256,968, while the four
realized maxima were 6.41e12 to 8.90e12 in the same units.
Local subtraction and squaring remains the exact terminal control
for a client who is already receiving the original ten scores.
A later encrypted consumer with field or wide-integer semantics
needs its own admitted representation. This result gives no runtime,
uniform correctness, matched security or useful extra packet claim.
[B307 transparent scout and terminal baseline](307-score-contrast-scout.md)

## Reproduction

The fresh native execution used macOS arm64, Go 1.25.2 and
Lattigo 6.2.0 under one ordinary CPU verification lease
`96dede0e-2369-422a-8971-438e9e439864`. Compiled source
`e423d6c6c037dd75701c21ad7a6fc3d16b0c65cd`.
Binary SHA-256
`0892a4cf79d11e97ea96d0d28c423eb8e0086a97ac20e51eab45e387da8b55b4`.
Raw SHA-256
`bf86009086918ff6b4c8552257241e20dbd682e18feb5f2d9bfea62027c1f66c`.
The native test command completed and recorded all four numerical
refusals. The artifact's `qualified` field is false.
[Native log](../../benchmarks/batch-307-masked-score-square.log)

```sh
output="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b307-masked-contrast \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 120 --wait-seconds 25 -- \
  env GOENV=off GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB \
  MOLLU_B307_SOURCE="$(git rev-parse HEAD)" MOLLU_B307_RECEIPT="$output/native.json" \
  sh -eu -c 'cd experiments/quantized && go test -mod=readonly -p=1 -c -o "$1" . &&
    "$1" -test.run="^TestBatch307NativeScoreContrast$" -test.count=1 -test.v' sh "$output/quantized.test"
python3.12 -B -S -m experiments.replay_b307_native_contrast --verify
```

The replay reproduces the bound historical receipt. A fresh launch
keeps the fixed public corpus and uses fresh cryptographic entropy.
Compare a new receipt by passing its `--raw` path and optional
`--binary` hash check to the same replay.
