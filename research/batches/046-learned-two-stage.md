# Batch 046 trains a two-stage integer classifier

Model protocol frozen 2026-12-03 KST after training-only feasibility
screens. The source archive is the same SHA-256-pinned Optdigits archive
as Batch 040. The supplied training rows at zero-based indices divisible
by five form the calibration set. The remaining rows fit the weights.
The supplied test partition is opened after selection. Both encrypted
comparators receive the same public model, input layout semantics and
ten-integer-score output contract. [Optdigits dataset](https://doi.org/10.24432/C50P49) ·
[Batch 040 model protocol](040-centered-integer-classifier.md)

## Model and training

Apply the fixed requester encoding `u[i] = (q*x[i]+8)//16` to pixels
`x[i]` in `0..16`. The encoded alphabet is `0..q`, and `q=16` is the
identity. Evaluate the first head on encrypted `u`.

```
h[j] = a[j] + sum_i (L[j,i]*u[i] + E[j,i]*(u[i]-u[i+1])^2)
z[j] = h[j] - hidden_center[j]
g[c] = b[c] + sum_j (U[c,j]*z[j] + V[c,j]*z[j]^2)
```

Pixel indexing is cyclic. `E[j,31]` is fixed to zero before training, so
the anchor encoding from Batch 043 remains available. The hidden
centers are integer midpoints of exact cyclic input intervals. The
requester can apply the quantizer and any equivalent public linear
input representation. The evaluator carries out both nonlinearities
and the contractions. Decryption releases the ten raw scores, with
ties in top-1 classification resolved by lowest class index.
[Batch 043 anchor](043-coefficient-quadratic.md) ·
[Square-activation network precedent](https://proceedings.mlr.press/v48/gilad-bachrach16.html)

Both heads fit one-hot labels with ridge 1 on normalized features,
an unpenalized intercept and independently integer-quantized weights.
The first head uses normalized feature denominators `q` and `q^2`
and score scale `S`. The second uses `S`, `S^2` and score scale `k*S^2`.
A certified nearest-even rounding of the real ridge solution seeds
four deterministic integer coordinate-descent sweeps. The sweep
order follows design columns. A floating enclosure that intersects
a rounding boundary triggers an exact fraction-free solve of the
integer ridge system. The refit linear control uses the same hidden
inputs and second-head score scale and excludes squares.

The fixed grid is `q ∈ {2,3,4,16}`, `S ∈ {16,24,32,48,64,96,128}`
and `k ∈ {1,2,4,8}`. A first head with every quadratic coefficient zero
is pruned. Admit a profile when its integer calibration accuracy is
at least 92.5%, its count is at least four above both the first-head
and refit-linear counts, and its conservative centered output
capacity `2*max_abs_centered_score+1` is at most `2^18`. The selected
profile minimizes capacity, breaks ties by lower hidden radius, then
higher calibration count and lexicographic `(q,S,k)`. The selected
weights and acceptance checks are fixed before reading test labels.

A mixed fourth finite difference on two pixel coordinates with all
other coordinates set to zero must be nonzero. Each coordinate uses
values `0,1,2`. The witness establishes that the declared ten-score
map has no exact polynomial of total degree at most three on the
encoded input cube. The profile requires this witness before test
evaluation. This scope concerns exact released scores.

## Envelopes and receipts

Use Batch 040's cyclic dynamic program with alphabet `0..q` to get
exact first-stage extrema and witness images. Compute conservative
second-stage intervals on the Cartesian product of those hidden
intervals. For each coordinate `z`, the integer extrema of each
term `u*z+v*z^2` occur at a box endpoint or one of the two adjacent
integers around its stationary point. Sum the per-coordinate extrema
and bias, then center for modulus accounting. These intervals enclose
the correlated images. Report raw-score capacities and the smallest
congruent prime separately for each future ring profile.

Store exact hidden and final fixture scores, integer witness replay,
split digests, model digest, held-out top-1 counts for the trained
quartic head and the two simpler controls, and empirical absolute
word maxima and nearest-rank 95th percentiles. The Batch 040 held-out
result is a reference trained under a different input representation
and fit split. The encrypted comparison uses both schemes on the
same selected Batch 046 model.

## Frozen-model result

The selected profile has `q=3`, `S=32` and `k=4`, giving first- and
second-head score scales of 32 and 4,096. It retains 55 first-head
quadratic coefficients and 59 second-head quadratic coefficients. The public
quartic witness varies nonadjacent pixel indices 0 and 8. Class 0 has
mixed fourth difference −8 across their 3×3 grid. Since both variables
must occur to at least second degree to give a nonzero difference,
the witness also certifies a cross-pixel dependence of the next square.
[Model, grid and witness](../../benchmarks/batch-046-learned-two-stage-model.json)

| Readout | Calibration, 765 rows | Held-out, 1,797 rows |
| --- | ---: | ---: |
| First head | 698 | 1,584 |
| Refit linear calibration | 702 | 1,606 |
| Quadratic calibration | 712 | 1,612 |
| Batch 040 one-stage reference | — | 1,670 |

The quartic model returns 89.71% held-out accuracy and changes 77
test labels relative to the refit linear head. This is a six-example
net improvement over the linear head and a 58-example gap to the
historical reference. Report classifier quality separately from
encrypted correctness and latency. [Batch 040 held-out count](../../benchmarks/batch-040-centered-digits-model.json)

| Word domain | Public radius | Observed max | Observed 95th percentile |
| --- | ---: | ---: | ---: |
| Centered hidden | 135 | 42 | 23 |
| Centered output | 87,599 | 29,513 | 22,958 |

Observed statistics pool the ten absolute words on each of the
1,797 test images, for 17,970 words per row. The first public
radius comes from exact cyclic optimization. The second comes from
the independent hidden box and covers the full input cube. The
combined integer plaintext capacity is 175,199. The first batching
primes at ring degrees 4,096 and 8,192 are 188,417 and 557,057,
respectively. The capacity calculation concerns the trained circuit
and omits cryptographic phase error. [Exact intervals and prime counts](../../benchmarks/batch-046-learned-two-stage-model.json)

```
python3 -m experiments.two_stage_digits
VECLIB_MAXIMUM_THREADS=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  python3 -m experiments.two_stage_digits --archive .check/b040/optdigits.zip \
  --verify benchmarks/batch-046-learned-two-stage-model.json
```

The first command checks the stored model, exact intervals, quartic
witness and all 84 scored fixtures without the archive. The second
retrains from the pinned archive and recomputes the selection and
held-out statistics. The 64 held-out fixtures and 20 exact hidden
extremizers carry their own digest.

## Joint output basis follow-up

Fixed 2026-12-03 KST as a separate parameter experiment on the
frozen model. Preserve the hidden stage, the first nine output
coordinates and the ten-score release. The evaluator uses the sum
`Sg = sum(g)` in output slot 9, whose integer second-head weights
are the sums of the original output weights. Recover the tenth
score by restoring the centers and subtracting the first nine
scores from `Sg`. [Batch 041 output recovery](041-joint-score-recovery.md)

For each signed output and each hidden word `z` in its known
integer interval `[lo,hi]`, bound the signed term `a*z+b*z^2`
by a secant when `b >= 0` and by a tangent at integer `t`
otherwise.

```
b >= 0      a*z+b*z^2 <= (a+b*(lo+hi))*z - b*lo*hi
b < 0       a*z+b*z^2 <= (a+2*b*t)*z - b*t^2
```

The first inequality follows from `(z-lo)*(z-hi) <= 0`. The
second follows from `b*(z-t)^2 <= 0`. Sum the affine terms and
substitute the trained first head. The resulting cyclic polynomial
has an exact maximum from the same cycle dynamic program over
the four-symbol pixel alphabet. Its maximum
is an upper bound for the signed output on the entire input cube.

Search public anchor vectors by initializing each hidden interval
at its five integer quartile positions. At most 12 rounds move
anchors a fraction `1/d` toward the current affine-maximizer
hidden words for `d` in `{2,3,4,6,12}`. Each round keeps only a
strictly smaller bound. In each orientation the exact replay checks
every selected affine term across its integer interval and reruns
the cycle maximization. Intersect the resulting signed bounds with
the independent box. Scope the modulus claim to exact mod-`T`
decryption and signed lifting of those certified words.

The sum coordinate lies in `[-8,524,49,820]` in this enclosure.
The largest centered transformed output radius is **71,877**.
Capacity **143,755** fits the prime **147,457** at degrees 4,096
and 8,192. The widest centered word has **1,851** whole units of
space to the signed limit. All 84 fixture decodes recover the ten
original integers. The source model hash, transformed head,
selected anchor and cycle witnesses, and centered lift parameters
are recorded separately from the original benchmark manifest.
[Joint certificate](../../benchmarks/batch-046-joint-output-basis.json)

```
python3 -m experiments.two_stage_joint_basis
python3 -m experiments.two_stage_joint_basis --generate \
  --verify benchmarks/batch-046-joint-output-basis.json
```
