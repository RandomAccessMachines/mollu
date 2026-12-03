# Batch 216 · Four query factors fit the tested value-error box

The exact prepared head fold separates all 32 queries in every tested
size under clean coefficient phases. Four queries per ciphertext are
the largest catalog size that guarantees correct centered decoding
for the value-only unit coefficient box. Eight already produce
a wrong field residue even with perfect gain and final lowering.
[Frozen contract](216-query-crt-head-fold-spec.md) ·
[Exact receipt](../../benchmarks/batch-216-query-crt-head-fold.json)

## Layout

Use `Y=X^512` inside `Z[X]/(X^(512b)+1)`. In each field the
degree-`b` subring splits at the odd powers of a primitive
`2b`-th root. Put the `b` query values into these CRT factors.
Each head gain and feature/head value becomes a polynomial in `Y).
The gain exponent in `X` is `h` and the value exponent is
`8f+7−h`. At coefficient residue `8f+7` modulo 512 a product
can only come from the same feature and the same head. The excess
degree always falls in residues 0–6. The selected subring
polynomial is therefore the sum of same-head products plus the
declared mean. Evaluation at its `b` roots recovers the separate
queries. The native one-query layout and the general coefficient
index proof describe the same reversed-head rule.
[Coefficient fold theorem](../../Mollu/CoefficientHeadFold.lean) ·
[One-query arithmetic](214-coefficient-theorems.md)

The centered lift of the interpolation coefficients is over the
known plaintext field. Dense CRT representations can amplify
value-phase errors even while every clean field relation holds.
For a fixed output coordinate, each gain coefficient is paired
with a distinct value error, with the negacyclic sign. An allowed
value error vector attains either endpoint of the decoder radius
`t ||A||₁`. This calculation grants zero gain, mean, final
rounding and relinearization errors. The prior gain error in B214
is an independent concern.

## Finite screen

The 32 ordered B168 pairs use the nominal B211 chart and the
original two fields at `Q0=87,961,108,481`. The 2,048 selected
query features per field and channel agree in all six nominal
size tests. The table's radius is the smallest no-wrap allowance
over the four field/channel combinations and all selected
coefficients of that size.

| Queries per ciphertext | Degree | Ideal QP tensors per packet | Value coefficient radius | Coefficients that can wrap in the unit box |
| ---: | ---: | ---: | ---: | ---: |
| 1 | 512 | 128 | 5 | 0 |
| 2 | 1,024 | 64 | 3 | 0 |
| 4 | 2,048 | 32 | 1 | 0 |
| 8 | 4,096 | 16 | 0 | 401 |
| 16 | 8,192 | 8 | 0 | 8,192 |
| 32 | 16,384 | 4 | 0 | 8,192 |

For size eight, field 50,177 and the high channel, the witnessed
corner is in the block starting at row eight. The decoder
argument at ambient coefficient 39 is `−44,119,129,131`, beyond
the lower centered endpoint `−43,980,554,240`. Evaluating its
damaged output polynomial gives 44,738 in the first changed query
where the correct field residue is 20,089. The exact replay
constructs the entire signed unit error vector and also records
its hash. The counts record that each listed coordinate has a
failing corner. They do not assume one error vector simultaneously
attains all endpoints. The tagged degree and radius do not
estimate the probability of a natural error.

The ideal tensor calls trade against ring size. The number of
coefficient positions per limb across those calls is 65,536 for
every row. Size four uses 151,552 multiply-add terms for the
direct dense interpolation of gains, differences and means, and
32,768 for the direct selected-output evaluations. These counts
allow faster transforms. They do not pay to assemble an encrypted
gain or to continue from the selected coefficients. No readout
mask prevents a secret holder from examining the other
coefficients. A deployment would need the appropriate disclosure
or a protected release, plus security analysis for the realized
ring and key inventory.

Local convolution over CRT components and coefficient inner
products are established mechanisms. The result identifies an
exact noise and occupancy limitation for this workload and
physical lift. Retain four as the largest useful prototype size
under the frozen idealized gate. Revalidate real value noise,
pre-existing lookup error and the packed output when connecting
a protected producer. The unit box gives no grounds for promoting
this layout yet. [NeuJeans §3.2](https://arxiv.org/pdf/2312.04356#page=7) ·
[Cheetah §3.1](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf)

```sh
python3.12 -B -m experiments.query_crt_head_fold --verify
```

The exact test ran with CPython 3.12.10 on Apple M1 Max macOS
ARM64 under an ordinary CPU lease. It used no encrypted evaluation
or timing observation.
