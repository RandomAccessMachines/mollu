# Batch 170 · Consume the encrypted two-token projection

Freeze 2026-12-03 KST at `ef19cce7f40ac4cd5fedaea187afb5d529f0e8c7`.
Use the pinned Stories260K B132/B154 roster of 32 independent
position-one pairs and its disjoint warmup. The five projected
inputs keep their B154 fixed-point definitions. Separately
encrypt the current token's actual 64-feature skip embedding.
The B154 projected result includes the public output matrix.
Apply the model's residual and first MLP RMSNorm directly to
that ciphertext at the next level boundary. Prune's equivalent
semantic boundaries are `attention_output_projection`,
`attention_residual`, `rms_mlp_variance`, `rms_mlp_inverse`, and
`rms_mlp`. Its `attention_mixed` requires the output matrix and
uses a different packing. This experiment uses the native
Mollu engine and the pinned model, with no Prune source changes.

A slot at `q + 32*h + 256*f` holds feature `f` and `f+32` as
its real and imaginary parts. The attention producer's head
fold makes `h=0` the valid projection. Offsets
`256*{1,2,4,8,16}` preserve both `q` and `h`. Add the skip at
all offsets so the unused groups also stay in the fitted
domain. In each group compute `S = sum_f z_f * conj(z_f)` and
`v = S/64 + 1e-5`. Fit the inverse root by degree-15 Chebyshev
interpolation on `[1/32,1/4]` from public domain data, then use
the trained RMS weights `a,b` as `(a+b)/2*z + (a-b)/2*conj(z)`.
Reuse the conjugate. Set both weight vectors to zero outside
head zero. Leave the valid outputs in the same public stride.

### Frozen mathematical targets

`Mollu.FeaturePanels.paired_feature_energy`: for any finite
width and complex vector `z`, the sum of `z_f*conj(z_f)` is
the complex image of the sum of squared real and imaginary
components. `Mollu.FeaturePanels.paired_feature_weight`: for
real `a,b` and any complex `z`, the above weighted conjugate
expression has real part `a*z.re` and imaginary part `b*z.im`.
Instantiate the existing `head_rotation` with feature width
one and block width 256 for the group-preserving shifts.
These identities describe exact slot arithmetic. Encoding,
rounding, evaluation keys, and the fitted error are separate.

### Executable admission

At `N=16384` preserve B154's nine-prime projection basis in
order, with six Q limbs below its consumed primes. The first
pilot uses six previously archived limbs. The final scale is
`2^34` at Q0. The live
attention ciphertext reaches the residual at Q6 and scale
`2^34`. All expected checked coordinates and metadata are
explicit. Reuse three prefix rotation keys for the variance
where their caps permit. Price the two additional feature
rotations, conjugation, skip request, and all raised key caps.

For each draw verify the checked 2,048 projected scalars still
meet `5e-4`. Verify every variance coordinate is finite and
inside the declared domain. Compare the inverse and final
norm with the fitted reference, and the final norm separately
with the pinned model's `1/sqrt(v)` and trained weights. The
successor gates are `5e-4` fitted complex error, `2e-3` model
component error and `5e-4` complex magnitude in unused final
slots. The new whole-cut model gate is separate from the
unchanged projection gate. Validate staged levels and scales
and use the real chained ciphertext without client feedback.
A failure must name its first failed checkpoint.

Run one correctness pilot followed by three fresh-key draws
if the pilot passes. One warmup and one packet per draw.
Keep stage decryption, issuance, and hashes outside online
time. A single-arm profile is diagnostic. It supplies a paid
strong CKKS successor for matching candidate measurements.
No concrete security, uniform precision, or novelty claim
follows from this profile. Record realized modulus exposures
and worker-specific resources. Retain all gate failures.
[B154](154-encrypted-projection-control.md) ·
[CKKS](https://eprint.iacr.org/2016/421) ·
[Packed matrix arithmetic](https://eprint.iacr.org/2018/1041) ·
[Polynomial Transformer nonlinearity](https://arxiv.org/abs/2607.04819)

### Scale repair after the first pilot

The original Q6 square prime leaves the normalized energy
at about `2^36.807`. Successive squarings amplify the surplus
and the Lattigo baby step cannot add a term whose scale exceeds
the accumulator. Replace only Q6 with `120259674113`, the first
prime of the form `7*2^34 + k*32768 + 1` for `k >= 0`.
The factor 7 is `64*radius`. This makes the actually decoded
coordinate enter the same P15 near `2^34`, with no change to
the normalization, scale contract, gates or consumed levels.
The new basis is a separate correctness profile. Retain the
failed original pilot and the realized ordered bases.

### Result

The repaired pilot and three fresh key blocks passed the complete
encrypted chain. The guard-group reference uses the full feature
sum plus the next-feature copy of the wrapped head prefix, minus
that prefix at the current feature. In the finite original-model
scan over 262,144 pairs, the valid head energy ranged from
0.044927 to 0.232866. The occupied and unused groups together
ranged from 0.033724 to 0.236416. These are finite public model
results. The actual encrypted energy coordinates were checked at
all 8,192 slots on every packet and warmup.

In the three-block profile, maximum component error on the
projection was `2.974e-4`. The maximum complex error after the
encrypted RMSNorm was `8.645e-6` relative to the fitted pipeline.
The maximum component error relative to the original model was
`6.934e-4`. The unused final slot magnitude was at most `4.760e-6`.
All outputs were degree one at Q0 and scale `2^34`.

Median diagnostic process CPU was 915.752 ms complete, 759.181 ms
through projection and 156.571 ms for the residual and RMSNorm.
The live projection had six more Q levels than B154. This is
a single-arm profile with retained correctness checkpoints. Key
payload was 308,805,632 B and the serialized bank 308,829,518 B.
Six requests totaled 17,828,692 B and the reply 262,462 B. The
maximum exposed QP was about 569.22 bits. The ordinary key
distribution and joint transcript still need a security assessment
for deployment. Peak memory was outside this test.

The next native pair can keep the same RMS suffix at Q6 with
B168's shared powers at a level offset of six. Its consumed
projection primes are unchanged. The structural forecast is
278,943,086 B serialized keys, 29,886,432 B below this control
before any optional compression, and 17,566,532 B of requests.
Neither the original B168 latency ratio nor its 21.15% key saving
applies to the extended workload. Confirm both independently.
The paired B171 campaign tests the forecast and observes the
actual complete CPU change. [B171](171-shared-rms-pair.md)

[Initial failed pilot](../../benchmarks/batch-170-untuned-scale-pilot-raw.json) ·
[Repaired pilot](../../benchmarks/batch-170-scale-repaired-pilot-raw.json) ·
[Full-ring raw profile](../../benchmarks/batch-170-profile-raw.json) ·
[Exact cap and gate replay](../../benchmarks/batch-170-projected-residual-rms-replay.json) ·
[Independent review](../reviews/batch-170-independent.md)

### Reproduction

Run from the root with Python 3.12, NumPy 2.3.5, Go 1.25.2,
and the pinned Stories260K file. The stored fixture binds the
public projection, residual, model weights and numerical reference.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -B -m experiments.stories_attention_successor --checkpoint /path/to/stories260K.bin
python3 -B -m experiments.replay_attention_successor \
  | diff - benchmarks/batch-170-projected-residual-rms-replay.json
root="$PWD"
out="$(mktemp -d "$root/.check/b170-repeat.XXXXXXXX")"
python3 tools/research_resources.py run --owner b170 --kind build --cpu 2 --ram-mib 4096 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -c -o "$out/quantized.test"
cd experiments/quantized
python3 "$root/tools/research_resources.py" run --owner b170 --kind experiment --cpu 2 --ram-mib 4096 -- \
  env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
  MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B154_FIXTURE="$root/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B170_FIXTURE="$root/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B170_MODE=profile MOLLU_B170_RECEIPT="$out/profile.json" \
  "$out/quantized.test" -test.run '^TestBatch170ProjectedResidualRMS$' -test.count=1 -test.v
```

Use the archived fixture for byte-level input binding. A finite
fit regenerated on another numerical platform can differ in its
binary64 values and requires independent numerical comparison.
