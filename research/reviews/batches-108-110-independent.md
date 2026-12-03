# Independent review of Batches 108–110

Reviewed protocols frozen at `f587356`, the executed Go paths,
the pinned Lattigo evaluator, and the archived artifacts. Local
replay on macOS arm64 with Python 3.12.10 checked the retained
Go 1.25.2 binaries. This review did not rerun encryption or
performance measurement.

## Keyed field transport

The two-LWE unpacking inverts the native negacyclic mask at
indices 0 and 1 and verifies that both samples have the same
originating mask polynomial. The output keeps both known body
coefficients. The coefficient-domain lift to degree 8,192
places the old index one at stride four. Native Trace of the
original and monomial-shifted ciphertexts isolates the two
coefficients. A real NTT of the isolated ciphertexts is needed
for ordinary BGV arithmetic. Source review identified this
pre-run representation issue and the measured implementation
performs that conversion within the reported transport cost.
[Transport source](../../experiments/quantized/stories_torus_residue_bridge_test.go)

For `p=1+λt`, the table encoding gives normalized residual
`m/t+p·e/2^64`. The archived switch reports the relevant phase
after the dimension change and after Trace. Let `z` be the odd
ciphertext-modulus phase after Trace. The native centered
reduction of `p·z` subtracts `Q·round(p·z/Q)`. Dividing its
residue by the metadata scale `−Qλ mod p` is equivalent to
decoding `round(p·z/Q)/λ mod p`. I replayed this coefficient
formula separately from the native batched slot check. Extra
nonconstant slot vectors can arise when nonconstant residual
coefficients also wrap. The archive traces the isolated
constant coefficient and records all-slot mismatch counts
after decoding. It does not record every intervening
nonconstant coefficient.

Across two independent key draws, `p=786433` returned the
expected word and its `+1` in all slots for all 752 samples.
The whole source and transport gate nevertheless fails. The
first draw contains one −11 address displacement at
`model:490:505:2` against the ten-step contract. The same small
field misses 22 and 12 fixed-scale ciphertext doubles in the
two draws. Doubling a represented plaintext by changing only
its metadata scale is a different operation and leaves the
raw phase unchanged. These misses diagnose the measured
native scalar operation under the unchanged scale. For
`p=5767169`, the isolated constant crosses its decode boundary
132 and 150 times after Trace, up from one pre-switch crossing
in each draw. The all-slot output failures reach 177 and 189.
This isolates additional error at Trace in the measured constant
phase and rejects the larger-field transport. It leaves direct
wide arithmetic from the small field unresolved. Batch 107
independently excludes a decoder of only this small field.
[Raw bridge](../../benchmarks/batch-108-torus-residue-bridge-raw.json) ·
[Exact bridge replay](../../benchmarks/batch-108-torus-residue-bridge-replay.json) ·
[Independent field alias](batch-107-independent.md)

The bridge serializes the ring-switch key and thirteen Trace
keys once per draw, 3,671,568 bytes plus the separately counted
source blind-rotation bank. The per-head timer charges two
ring switches and four thirteen-step Traces. It excludes the
blind rotations and the trusted reads. It measures delivery to
a constant broadcast, with no packed encrypted handoff to
the three fields of Batch 109.

The frozen and implemented Lean interfaces agree. The
polynomial theorem preserves a shared integer congruence.
Both rounding statements assume their respective half-cell
inequalities. The second applies to the transported phase
after all representation changes. These statements neither
derive a switch noise bound nor prove subsequent field
arithmetic safe, as the two trace regimes and the doubled
phase samples illustrate.
[Frozen statements](../batches/108-residue-lean-targets.md) ·
[Lean file](../../Mollu/TorusResidue.lean)

## Projected attention arithmetic and control

Batch 109 evaluates the same integer expression across both
arms. The packed rows compute `a₀S³+a₁S²m` and `a₂S+a₃m`,
then multiply by the prepared squared rows `(1,m²)`. With
`q₃,q₂,q₁` the packed rescale sequence, let `b=q₃q₂q₁`
modulo the plaintext field. The first product computes the
line at scale `b`. The square has scale `1/q₃`. The second
rescale gives scale `b/(q₃q₂)=q₁`, and the last returns scale
one. Each row takes `C(U+V)/4`. Three head folds and the row
swap then give the stipulated mean plus contrast. Horner uses
four products and four levels. The packed arm uses the same
four products over three levels and one extra low-cap Galois
key. The earlier selector arm and the attempted two-field
program failed. The accepted packed arm requires two freshly
prepared gap-layout ciphertexts per field.

The actual three plaintext primes cover a product of
`14204845831444430849`, above the full-model centered width.
The implementation loads the same realized relinearization and
Galois objects for each field within an arm and draw; it still
encrypts and computes each field separately. Raw coefficient
payload is 4.5 MiB for Horner and 3.5 MiB for packed. Serialized
components are 4,719,664 and 3,670,992 bytes. The independent
paired ratio recomputes to `0.9580193`, all four pairs in
favor of packing under the held-out preparation and fixture.
The operands are freshly encrypted for their layouts in each
arm. There are two independent BGV key draws. The first packet
contains eight independent token pairs. The second contains
eight copies of the ninth. Horner could make use of its second
row with other queries. In this experiment the second row
repeats the first. The worker checks every physical slot in
each field and combines the three residues for each reported
feature by CRT.
[Modular protocol](../batches/109-modular-value.md) ·
[Raw integer suffix](../../benchmarks/batch-109-modular-value-raw.json) ·
[Failed pilots](../../benchmarks/batch-109-modular-value-pilot-failures.txt)

Batch 110 reaches the same projected model output on the same
nine pairs and quantized unary values. It includes its stock
CKKS degree-47 gate, encrypted value product, mean, and three
head folds through `Q12` at `2^34`. Preparing the normalized
high-precision gap and encrypted mean and difference is outside
its timer. Four measured packets use two independent CKKS key
draws and a disjoint warmup in each draw. All complex slots were
checked by the worker. I replayed each of the 32 archived per-lane
witnesses and the checked maximum `2.8996294e-4`. Archived CPU
median is `2.7098485 s`; serialized key bank and output are
506,480,638 and 6,816,254 bytes, respectively. Recomputed raw
key payload is 483 MiB from one level-19 relin and three
level-12 rotations at degree 32,768.
[CKKS protocol](../batches/110-packed-attention-control.md) ·
[Raw CKKS continuation](../../benchmarks/batch-110-packed-attention-raw.json)

The three-field arithmetic establishes an executable low-cost
suffix from given encrypted coefficients. CKKS begins before
its nonlinear gate and returns one ordinary approximate
ciphertext. The field experiment starts after lookup using
trusted fresh encryption and returns three ciphertexts requiring
CRT to interpret together. Neither arm generates encrypted
gaps or projected unary state from earlier model layers.
The useful slot layouts, input gap precision, modulus, noise
headroom, and key exposure differ. The local timing windows
and distinct independent draws support descriptive stage costs.
A paired full-pipeline speed or concrete-security comparison
needs the missing composable encrypted lookup and equivalent
input and output use.

```sh
python3 -m experiments.stories_torus_residue_bridge \
  --binary .check/b108-bridge/quantized.test --require-transport \
  | diff - benchmarks/batch-108-torus-residue-bridge-replay.json
python3 -m experiments.stories_modular_value replay \
  --binary .check/b109/quantized.test \
  --verify benchmarks/batch-109-modular-value-replay.json
python3 -m experiments.stories_packed_attention \
  --binary .check/b110/quantized.test \
  --verify benchmarks/batch-110-packed-attention-replay.json
```
