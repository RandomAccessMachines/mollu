# Batch 116 · Full cubic with prepared gap powers

Frozen 2026-12-03 KST against `e7e5a8971e73e0cd373a4eb91b529b290255e114`
following the first guarded external-product and paired high-block
checks. Test the complete cubic numerator under the same 59-bit
carrier and public address rule. Use the same four B115 probes and
two independent binary key draws. Fix radix `2^10`, all six
coordinate planes, the B106 `d3` blind-rotation bank and the B114
three-level `2^11` prepared GGSW gadget.
[Finite integer target](107-modular-attention-width.md) · [Guarded product](114-asymmetric-digit-product.md) · [Paired high block](115-paired-horner-step.md)

Let `S = 512` and let `G` be the same signed nearest 9-bit
quantized input word. Construct two paired semantic lookup tiles
per plane. Their even coefficients hold `S^3 a0` and `S a2`, and
their odd coefficients hold `S^2 a1` and `a3`, respectively. Call
them `P01` and `P23`. The first radix plane of `P01` is a public
all-zero tile, since both scaling factors are divisible by `2^10`.
Skip its rotation. The remaining public layout uses eleven
rotations per head. Both arms consume the same resulting masked
tile ciphertexts. The reference output at each even index is
`S^3 a0 + S^2 a1 G + S a2 G^2 + a3 G^3` modulo `2^59`.

The repeated Horner control starts with `X^−1 P23`, multiplies by
prepared `G` and adds `P23`, multiplies by the same `G` and adds
`X^−1 P01`, then applies `G` once more and adds `P01`. The alternate
schedule computes `P01 + X^−1 G P01 + G^2 P23 + X^−1 G^3 P23`.
It issues two, three and five balanced GGSW digits for `G`, `G^2`
and `G^3`, including zeros. Horner reuses the exact same first two.
The client must know the quantized gap before both issuance paths.
Charge actual per-request material and separate issuance.

Balanced digits act through coordinate shifts. Multiplication by
`B^j` moves a coordinate up `j` places, with factor `b/r = 2`
if it lands at the last plane after a nonzero move. Overshoots
are dropped. All input supports, iteration counts and arms are
fixed by the public layout. Padding and the output ring metadata
remain identical. Inspection covers the intended selected word,
every even coefficient, and each arm's whole graded polynomial.
The expected odd output can be nonzero.

Time the shared lookup once per paired ciphertext and each product
schedule separately, following a warmup. Measure the three prepared
digit issuances separately. Count every external product, wire byte
and failed test case. Report stage residuals and use exact public
integer formulas and the archived selected torus phases to replay
the numerical decision. These local diagnostics exclude the
generation of encrypted gap powers from an already encrypted gap,
value mix, layout conversion and joint related-key security.

Independent review corrected the cube digit count from four to five
before any measurement. The fixed extreme `G = −9728` has magnitude
`920599396352` when cubed, exceeding the balanced four-digit interval.

## Outcome

One new same-secret pair of LUT tiles was evaluated for each probe.
The eight resulting inputs matched the complete intended graded
polynomials. All observed address displacements were at most five
steps. The alternative prepared-power schedule returned the exact
complete cubic on all eight probes at every ring coefficient.
Ordinary Horner returned the first stage exactly on all eight probes,
the second on two, and the final stage on none. A first-stage pass in
the same digit representation therefore does not qualify deeper
products from a repeated gap.

| Local diagnostic | Repeated Horner | Prepared powers |
| --- | --- | --- |
| Correct coefficient-zero products | 0/8 | 8/8 |
| Entire correct output polynomials | 0/8 | 8/8 |
| Maximum selected digit residual | 493.8845 | 0.03454 |
| External products per head | 33 | 44 |
| Median product CPU | 2.565 ms | 3.360 ms |
| Prepared digit ciphertexts | 2 | 10 |
| Serialized prepared digits per head | 393,280 bytes | 1,966,400 bytes |

On draw 0 the `witness:5:113:0` branch reached a required value of
`506200431352`. Repeated Horner performed two exact stages and then
returned `505131933436`. Its digit residual grew from `0.00142`
to `0.08382` to `4.94564`, with the single gap GGSW reused. The
three-part prepared-power schedule avoids repeatedly amplifying
the same lookup error. The raw data preserve failures on the
nominal model, boundary, and extreme probes.

The common eleven-rotation lookup had `304.472 ms` median process
CPU per head. The eight-head projection is about `2.46 s` for this
lookup and prepared-power body, before issuance, gap construction,
value mixing, projection, or output conversion. The eight-head
prepared power input alone costs `15,731,200` serialized bytes if
sent independently. Median issuance CPU for the three powers was
`1.962`, `2.916`, and `4.869 ms` per head. The `123,863,080`-byte
source bank is still required. The 59-bit rank-one output occupies
six torus GLWE planes. This succeeds at the intended nonlinear cut.
Batch 110's `2.710 s` prepared CKKS cut already pays for the value
product and head summation. The two different cuts and key
distributions do not establish an end-to-end comparison.
[Raw observations](../../benchmarks/batch-116-prepared-cubic-raw.json) · [Selected-word replay](../../benchmarks/batch-116-prepared-cubic-replay.json) · [CKKS control](110-packed-attention-control.md)

### Reusing the existing noisy gap

A separate replay checks whether a server could start from the
existing B106 short LWE without a lower-error encrypted gap
producer. One step of its quantized `G` is `2^49` torus words.
The configured LWE Gaussian noise width is also `2^49`. Even with
the trusted decrypted phase, exact nearest-even rounding recovers
the nominal `G` on just `67/188` original packets and on `55/144`
model heads. The recorded slips range from `−3` to `3`. This is
evidence about the nearest-phase producer under the archived
noise, rather than a bound for arbitrary samplers or public
side information.

The replay then substitutes those trusted rounded gap words into
the exact B109 projected expression. It leaves the actual selected
B106 coefficient rows, quantized unary arrays, references and
`5e-4` gate unchanged. The two draws yield `17/18` complete
cases within the gate. The failed case is `(349,472)`, draw 0,
feature 52 with peak `0.0005051524410`. This optimistic screen
charges no further conversion or arithmetic error. It identifies
a necessary change to the current plan: use a lower-error gap
producer or qualify a different approximation population.
[Archive](../../benchmarks/batch-116-noisy-gap-projection.json)

```sh
mkdir -p .check/b116
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b116/quantized.test .)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B116_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B116_RECEIPT=../../.check/b116/next-raw.json \
  ../../.check/b116/quantized.test -test.run '^TestBatch116PreparedCubic$' -test.v -test.count=1)
python3 -m experiments.stories_prepared_cubic --raw .check/b116/next-raw.json --binary .check/b116/quantized.test
python3 -m experiments.stories_prepared_cubic | diff - benchmarks/batch-116-prepared-cubic-replay.json
python3 -m experiments.stories_noisy_gap_projection | diff - benchmarks/batch-116-noisy-gap-projection.json
```
