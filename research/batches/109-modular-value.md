# Batch 109 encrypted integer attention continuation

Protocol frozen on 2026-12-03 KST at `f587356` before encrypted
execution. Test whether a packed integer suffix can retain the
four rounded lookup symbols, evaluate the cubic, mix encrypted
values, and finish one complete projected two-token attention
output. The lookup-to-BGV bridge is a separate intervention.
[Raised lookup](106-raised-cubic-parameters.md) ·
[Exact BGV/BFV arithmetic](https://eprint.iacr.org/2021/204) ·
[Ring packing and slot preparation](https://eprint.iacr.org/2023/1244.pdf#page=25)

## Representation and baseline

For gap numerator `m` at public denominator `S`, set
`C = 2^17 S³` and `F = a₀ S³ + a₁ S² m + a₂ S m² + a₃ m³`.
The encrypted unary projected values `U` and `V` are independently
rounded before subtraction. They come from `W_O,h V_h(token)`
at denominator `2^w`. Compute `C·(U+V)/2 + F·(U−V)` in each
head and sum the eight heads. Divide the exact output by `C·2^w`.
The projection is in the prepared unary states, so creating
that layout from a conventional encrypted cache still has a cost.

The stock Horner comparator executes four products on one row
per request, including the value product. Its two rows use the
same fixtures. The packed alternative puts `a₀S³+a₁S²m` on
the first row and `a₂S+a₃m` on the second. At the second
depth it multiplies the rows by `1` and `m²`, respectively.
The third depth multiplies by `U−V`. Add half the mean
contribution to each row, then add the row swap. The first
depth has two independent multiplications. Both arms use four
ciphertext products. Static counts also include the public
row selection and one extra Galois identity in the packed arm.

Both use plaintext-field CRT in degree 8192. Within each arm
and key draw, all plaintext fields share the exact same realized
RLWE evaluation-key material over the common ciphertext basis.
Every field still needs its own ciphertexts and complete
evaluation. The packed arm starts one Q limb below Horner
and uses a relinearization key capped at that input prefix.
All head rotations and the row swap are at level zero.
Use Q bit targets `(49,31,31,31,31)` and one P bit target `40`
for both, with exact realized primes in the receipt. Select
the plaintext split by minimum validated lane count from the
two approximately 31-bit primes and the three approximately
21-bit primes listed by the fixture exporter. Check full coverage
of the finite output range before attempting either profile.
If neither qualifies record the first failed stage. Preserve
the distinction between a modulus-table screen and joint
security across the common secret, fields and any future bridge.

The first profile missed the exact gate. Its two-field run first
failed a checked Horner value product. With the three smaller
fields the checked pre-fold coordinates passed, but exact output
failed in the highest field. Before the follow-up, freeze one
change to the modulus allocation: `(53,30,30,30,30)` with the
same P bit target `40`. This moves four bits to the final prime
under the same total target, leaving the output precision,
baseline, plaintext fields, order and input fixtures unchanged.
Keep the failed allocation reproducible using
`MOLLU_B109_ORIGINAL_Q=1`. `MOLLU_B109_TRACE=1` enables the
trusted two-coordinate diagnostic and disqualifies its timing.

On the rebalanced basis, small-field Horner reached the output
gate on its first complete packet. The packed variant with a
plaintext selector failed its first small-field output. Probe
one causal alternative on the same basis. Supply the additional
encrypted gap layout `(1,m)` at the input and square it directly
to `(1,m²)`. This replaces the batched plaintext selector and
public addition with an extra ready input ciphertext. Maintain
every other stage and hold the peak error gate fixed. The
original selector path remains reproducible via
`MOLLU_B109_SELECTOR=1`. A deployment using the new path must
provision both gap layouts.

## Fixtures and measurements

Use the nine frozen B102 held-out token pairs and table rows from
the two passing three-digit B106 lookup draws. Use the gap and
unary precision from the B107 full-model screen. The fixture
retains separate integer unary projections, the rounded gap,
each lookup coefficient and a public complete output reference.
In a row, `lane + 8·feature + 512·head` indexes one field
residue. Use eight distinct pairs in the first request and the
ninth repeated across lanes in the second. Ordinary outputs have
all 64 features, repeated across the head blocks. Validate all
slots in each field and reconstruct each signed feature by CRT.
The acceptance threshold remains `5e-4` maximum absolute
complete projected feature error on the frozen finite cases.

All inputs are freshly encrypted at their declared ciphertext
scales. The evaluator measures from the ready input ciphertexts
to the final encrypted folds, including rescaling, row masks,
value addition and the projection-head sum. Key generation,
plaintext preparation, encryption, CRT decode, reference and
output serialization are outside. Record exact per-field wall
time, process CPU, allocation bytes, output level and wire size.
These are diagnostic with no cross-project reservation. Time
and material are reported per ciphertext field and per unique
loaded key family. The stock CKKS result in Batch 105 stops
before encrypted value mixing and uses a different ingress and
security scope. Compare operation and key costs without treating
these stage timers as a matched end-to-end speed ratio.
[Stock CKKS gate](105-packed-odd-gap-gate.md)

## Outcome

Two fresh BGV key draws completed four paired packets. In every
field both versions matched the exact signed output in all 8,192
decoded slots. The checked CRT outputs cover all nine attention
pairs under both archived address selections. Unrounded real
references include the mean. Maximum sampled feature error was
`3.13405e-4` with nine fractional gap bits and thirteen fractional
unary bits. The held-out maximum signed numerator was 58 bits.
Both paths returned degree-one batched ciphertexts at level zero,
with invariant BGV scale one and the same semantic denominator
`2^57`. Each ciphertext passed an exact serialization round trip.
The same realized evaluation-key bank was used in each of the
three fields within an arm and draw.
[Fixture](../../benchmarks/batch-109-modular-value-fixture.json) ·
[Raw results](../../benchmarks/batch-109-modular-value-raw.json) ·
[Independent integer replay](../../benchmarks/batch-109-modular-value-replay.json)

| Quantity per packet across three fields | Horner | Packed with the extra gap layout |
|---|---:|---:|
| Fresh prepared input ciphertexts | 21 | 18 |
| Maximum deployed Q level | 4 | 3 |
| Distinct Galois keys, counted across fields | 3 | 4 |
| Unique serialized key bytes | 4,719,664 | 3,670,992 |
| Serialized output bytes | 394,170 | 394,170 |
| Median online process CPU time | 43.231 ms | 41.738 ms |
| Median online allocation bytes | 25,685,188 | 20,575,236 |

The diagnostic median paired CPU ratio was `0.958019`, with all
four pairs lower for the packed arm. Process peak RSS, measured
with both arms present at different stages, reached 70,221,824
bytes. It is a process high-water mark, not an arm-specific
deployment memory result. Standalone key bytes fell 22.22%.
The serialized key count sums the native key components and
excludes an outer map envelope. Their raw coefficient totals are
4.5 MiB for Horner and 3.5 MiB for the packed variant.
The ready packed arm uses 9 MiB of raw input coefficient
payload, compared with 13.125 MiB in Horner. This is a geometry
calculation at the executed levels and excludes headers. Horner
could put distinct requests in its two rows, so this comparison
alone gives no throughput ranking for a full production batch.
The separate two-field tests failed. This does not establish a
minimum CRT lane count over all parameters. The optimized
unary preprojection, balanced evaluation and CRT all have
known precedents. No new encryption primitive is claimed.
[Failed pilot observations](../../benchmarks/batch-109-modular-value-pilot-failures.txt)

The actual Q primes are `(9007199255019521, 1073692673,
1073643521, 1073872897, 1073971201)` and `P=(1099511480321)`.
The packed arm excludes the last Q prime. Both use the three
plaintext primes `(2277377, 2424833, 2572289)`. Their keys use
Lattigo's independent ternary coefficient law with nonzero
probability `2/3` and the discrete Gaussian error of parameter
`3.2` truncated at `19.2`. This establishes the realized profile.
It does not establish joint security against all the related-key
and multi-field exposures, with or without switching keys.

The useful result is an independently checkable encrypted suffix
and a priced alternative to the selector. Issuing the prepared
unary state, supplying both gap layouts, packing the B108
coefficient-domain output into correctly scaled BGV slots, and
re-entering the rest of the model all still require explicit
encrypted handoffs. The result cannot rank complete AI costs.

## Scope of a direct handoff from Batch 108

Even a noiseless direct handoff with unchanged dyadic lookup
words cannot provide both packed coefficient rows by metadata
alone. At a single compatible plaintext field `p` and
ciphertext modulus `q`, write `λ_k=(p−1)/t_k`, with
`(t₀,t₁,t₂,t₃)=(2^18,2^18,2^16,2^14)`. The direct bridge
choices have relative `λ` factors `(1,1,4,16)` and field scale
`−qλ_k`. Changing that scale to `−qλ_k/S^(3−k)` decodes the
required multiple `aₖS^(3−k)` without changing the ciphertext
phase. Standard BGV metadata specifies one common scale per
ciphertext. Equal metadata for the constant rows therefore
requires `p` to divide `4S²−1`. The slope rows require `p` to
divide `16S²−1`. For `S=512` the factorizations are
`3·5²·11·31·41` and `3·23·89·683`, respectively. Their largest
prime factors are below the minimum possible full batching
prime for degree 8192. They are also below the stronger B108
compatibility constraint. Thus the merged rows require an
arithmetic scale-alignment step, new lookup phases, or a
representation with separate row scales. This is an exact
constraint on the specified handoff. It leaves keyed packing
and new encodings open. [Bridge definition](108-torus-residue-bridge.md)

## Reproduction

Measured with Go 1.25.2 on Darwin arm64. Each accepted arm runs
at the declared packet order without separate warmup. The first
request contains eight distinct pairs and the second has one
pair duplicated across lanes. The archived diagnostic time uses
only two fresh draws. The fixture regeneration reads the pinned
checkpoint from the sibling repository without writing to it.

```sh
mkdir -p .check/b109
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_modular_value fixture \
  ../prune-fhe/build/session-v2/assets/stories260K.bin --gap-frac 9 --value-frac 13 \
  | diff - benchmarks/batch-109-modular-value-fixture.json
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c \
  -o ../../.check/b109/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=1700MiB \
  MOLLU_B109_PILOT=small-fields \
  MOLLU_B109_FIXTURE=../../benchmarks/batch-109-modular-value-fixture.json \
  MOLLU_B109_RECEIPT=../../.check/b109/fresh-raw.json \
  ../../.check/b109/quantized.test -test.v -test.run '^TestBatch109ModularValue$')
python3 -m experiments.stories_modular_value replay \
  --verify benchmarks/batch-109-modular-value-replay.json
python3 -m experiments.stories_modular_value replay --raw .check/b109/fresh-raw.json \
  --binary .check/b109/quantized.test
```

To reproduce either rejected selector split, use the same Go
command with `MOLLU_B109_SELECTOR=1` and `MOLLU_B109_TRACE=1`.
Omit `MOLLU_B109_PILOT=small-fields` for the two-field attempt.
Set `MOLLU_B109_ORIGINAL_Q=1` for the first modulus allocation.
The first failing fresh draw can produce different residues.
