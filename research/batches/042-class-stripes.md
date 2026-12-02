# Batch 042 class-striped SIMD baseline

The frozen Batch 040 model and score contract stay fixed. Give both
BGV and CKKS the same mask-free packing so that an alternative
algorithm has to beat a control that already shares reductions
across output classes. Use the original ten scores at `T=65537`
for BGV and retain the `0.25` raw-score gate per CKKS coordinate.
The client rounds CKKS coordinates before restoring public
midpoints. Evaluation keeps degree one and level one with no
output rescale. [Frozen model](../../benchmarks/batch-040-centered-digits-model.json) ·
[Batch 040 contract](040-centered-integer-classifier.md)

## Schedule frozen before encryption and timing

At `N=8192`, each BGV row or CKKS complex slot array has `4096`
positions. For `64` features and query width `W`, let `K=4096/64=64`
and `H=K/W`. Use widths `1, 8, 16, 32`. Slot `K*f + W*t + q`
holds feature `f`, class-pair tile `t < H`, and query `q < W`.
Use a single encrypted input with pixels copied across tiles. Put
both BGV score components in its two CRT rows or both CKKS score
components in the real and imaginary parts after squaring a
real input difference. Store `H` class pairs per output ciphertext.
Unused tiles have zero public weights and biases.

Rotation by `K` keeps `(t,q)` fixed and increments the cyclic feature
index. Use it once to form neighboring differences and square with
relinearization. For each group, multiply by two pre-encoded public
plaintexts and add the products. The six shift-add steps at
`K, 2K, ..., 32K` double the covered feature interval at each step.
After six steps, every feature copy of `(t,q)` holds its full weighted
score. Add the centered bias. Recover each intended class and query
from feature zero, and check every physical lane. The distinct keys
are the same six Galois elements and one relinearization key for all
four widths. The evaluation uses no layout masks.

| Queries | Class pairs per output | Degree-one outputs | Runtime rotations |
| ---: | ---: | ---: | ---: |
| 1 | 64 | 1 | 7 |
| 8 | 8 | 1 | 7 |
| 16 | 4 | 2 | 13 |
| 32 | 2 | 3 | 19 |

The Batch 040 schedule used five output ciphertexts and 31 rotations
at widths 16 and 32. This experiment measures the new controls on the
same frozen graph. Broad use of the same packing and cyclic sums is
established. [Halevi and Shoup](https://eprint.iacr.org/2018/244) ·
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.html)

## Reproduction and scope

Use the passing balanced Batch 040 geometry, exact Q primes
`17592186028033,17592186175489`, and exact P prime `35184372121601`.
Use the standard CKKS path with input scale `2^29`, edge-weight
scale `2^26` and resulting output scale `2^84`, and the ordinary
BGV path at scale one. Match degree, level, Q, P, secret/error
distribution, counted keys and output format between schemes.

The clear regression checks both components for every physical
lane at all four widths with independently scored fixtures. The
encrypted correctness command checks all 32 held-out images and
20 extremal records in each scheme and width. Repeat a deterministic
prefix of an available fixture set to fill a partial final batch.

The timed run uses four independently issued key banks per scheme,
ordered BGV/CKKS, CKKS/BGV, BGV/CKKS, CKKS/BGV across draws. One bank
per scheme and draw serves all widths. Each width uses two extremal
warmups and four fresh encryptions of held-out batches. A width-32
cycle repeats the same public inputs by design. Go uses one logical
processor. Evaluator timings begin at the neighboring rotation and
end at the centered bias addition of the last output. Record
preparation, key issue, encoding, encryption, client decryption,
decode plus release, and actual serialized bytes separately. Record
whole sample-loop allocation, garbage collection and process user
and system CPU costs. Gate every evaluated lane outside the evaluator
span. Treat the unreserved elapsed times as diagnostic observations.

```sh
cd experiments/quantized
GOGC=100 GOMAXPROCS=1 go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch042StripedDigitsClear$'
GOGC=100 GOMAXPROCS=1 MOLLU_STRIPED_042_CHECK=1 go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch042StripedDigitsEncrypted$'
GOGC=100 GOMAXPROCS=1 MOLLU_STRIPED_042_RECEIPT=/tmp/mollu-b042-unused.json go test -mod=readonly -p=1 -count=1 -v -run '^TestBatch042StripedDigitsTiming$'
```

The output contract gives one client its own queries and public-model
scores. Padding and duplicated output coordinates are auditable.
This comparison changes neither the training procedure nor the security
analysis. Uniform noise, concrete deployment security, and a formal
backend refinement remain open.

## Outcomes

Both encrypted arms passed the full 32-image held-out fixture and
all 20 extremal records at each width. This includes duplicate and
padding lanes. BGV recovered all tested residues exactly. CKKS had
maximum coordinate errors of 0.141, 0.169, 0.186 and 0.168 raw score
units across the four widths. Restoring midpoints after rounding
returned every original score. The clear slot recurrence passed
independently. [Encrypted check](../../benchmarks/batch-042-striped-encrypted.txt)

| Queries | BGV median online | CKKS median online | Paired median BGV / CKKS | Paired observed range | Output bytes per arm |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 9.719 ms | 9.660 ms | 1.00377 | 0.97864–1.02566 | 262,478 |
| 8 | 9.681 ms | 9.680 ms | 1.00111 | 0.97013–1.01525 | 262,478 |
| 16 | 16.924 ms | 16.979 ms | 0.99983 | 0.96560–1.01259 | 524,956 |
| 32 | 24.130 ms | 24.158 ms | 0.99919 | 0.92876–1.04143 | 787,434 |

Both arms serialize a 262,478-byte input and a 5,506,630-byte
key bank reusable at all widths. Each row of the table uses 16
observations per scheme. Paired ratios match the public batch and
independent bank-block index. These measurements were produced on
Apple M1 Max, macOS ARM64, with Go 1.25.2 and no host reservation.
The initial host sample showed ordinary desktop and Codex processes.
The identical packing improves both schemes' count of rotations and
output ciphertexts. Against striped CKKS the exact integer path
shows no consistent evaluator speedup or wire reduction at these
parameters. [Recorded samples](../../benchmarks/batch-042-striped-digits-m1max.json)

The sum of the timed encode, encrypt, evaluate, decrypt and
decode/release phases has medians of 10.720 versus 13.109 ms at
width one, and 25.697 versus 34.055 ms at width 32, for BGV and
CKKS respectively. Both recipient implementations decode their
full physical arrays. Median sample-loop allocation at those widths
is 1.758 versus 3.436 MiB, and 2.805 versus 7.837 MiB per sample.
The allocation scope includes gates and serialization and measures
heap churn. It gives no live residency or peak process claim.
The single-query striped CKKS arm is the stronger slot-domain
control for testing coefficient representations. A coefficient
candidate that can use the same efficient coefficient layout in
CKKS also needs the latter matched control.
