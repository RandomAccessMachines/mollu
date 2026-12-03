# Batch 082 independent review

## Matched circuit and scope

The two arms use the same ordered Q primes, factor-64 normalization
transport, position-zero fitted attention, W1/W3 diagonal, ordinary
W2 quotient and final residual. Both W2 builders call the same
stride-one residue algorithm under a 256-slot tag. The ordinary
projection and down map use the same 64 rotation offsets. Both
match the physical output with a complex absolute-error norm.
The complex gate checkpoint compares against the packed clear W1/W3
projection, including the zeros past the last hidden coordinate.
The pinned fixture's FFN input equals its normalized predecessor
checkpoint elementwise on the qualification roster. The normalization
observer sees the original coordinate before the public scale retag,
and the W1/W3 masks contain the reciprocal factor. [Frozen protocol](../batches/082-matched-first-layer-special-basis.md) ·
[Go implementation](../../experiments/quantized/stories_first_layer_basis_test.go) ·
[Exact quotient correspondence](batch-079-independent.md)

The pairing uses a fresh shared secret across both bases per block.
The shared input is a single Q-only ciphertext encrypted by the one-P
arm. The runner verifies the serialized digest after each evaluation.
Each arm generates its own relinearization and Galois keys under its
actual special basis. The two-P arm creates and charges the extra P
limb in every prepared transform. The two compared deployments would
expose different joint transcripts, and the experiment generates both
transcripts under the same test secret. The raw distributions use
IID uniform ternary coefficients and the pinned Gaussian sampler with
`Sigma=3.2` and `Bound=19.2`. Joint related-key security and a security-
matched performance comparison remain open. [Key construction](../../experiments/quantized/stories_first_layer_wide_p_test.go) ·
[Pinned Lattigo sampler defaults](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/security.go)

## Independent key geometry

The width-eight decomposition for offsets 0 through 63 requires
rotations 1 through 7 and positive multiples of 8 through 56. The
attention transform covers the corresponding W1/W3 and W2 consumers
at level 13. The RMS rotations at level 18 upgrade six of these
elements. The resulting inventory has
six level-18 and eight level-13 Galois keys, level-one conjugation,
two level-zero output folds and a level-19 relinearization key.
The row count at cap `L` with `p` special limbs is `ceil((L+1)/p)`.
Each row holds two polynomials with `L+1+p` limbs. The byte comparison
adds the pinned serializer's per-key, per-digit and per-limb headers.
These are storage and representation calculations. The process runs
both sets and its RSS has that combined scope. [Exact executable replay](../../experiments/stories_first_layer_basis_replay.py)

| Basis | RNS rows | Coefficient bytes | Native serialized key bytes | Prepared coefficient bytes | Max log₂(QP) |
| --- | ---: | ---: | ---: | ---: | ---: |
| One P | 250 | 2,301,624,320 | 2,301,707,262 | 436,207,616 | 749.41282 |
| Two P | 129 | 1,250,951,168 | 1,250,996,238 | 486,539,264 | 801.41282 |

The represented bank saves 45.65% in the two-P configuration. Its
prepared transforms add 50,331,648 coefficient bytes and its largest
exposed key modulus is about 52 bits larger. The degree and active Q
prefixes alone do not establish equivalent security.

## Recorded qualification

The two fresh paired key draws cover 16 ciphertext pairs. Both arms
pass 15 of 16 paired requests. For token 128 on the second draw, both
pass the complex gate and first fail at the level-zero FFN checkpoint.
Both also exceed the `5e-4` physical final-output limit. The largest
deviations in the two arms occur at different physical slots, 10580
and 7636, with the same feature index 20 modulo 64. The failure is
localized after the matched complex gate. The recorded checkpoints
leave the activation, W2, real extraction, rescale and final folding
contributions unresolved. [Raw qualification](../../benchmarks/batch-082-first-layer-qualification.json)

| Token 128, second draw | One P | Two P |
| --- | ---: | ---: |
| Complex gate max error | 2.5482e−6 | 2.3223e−6 |
| FFN full-physical max error | 5.3833e−4 | 5.7005e−4 |
| Final full-physical max error | 5.3806e−4 | 5.7028e−4 |

Request and response sizes agree at 10,486,382 and 524,606 bytes.
The Go runner decoded the ordinary output, then recorded the first
physical-checkpoint failure and returned before writing the release
and original-model metrics for those two samples. The 15 available
release records per arm have about 0.5985% aggregate original-model
error and 3.94% worst error. Those statistics cover that subset. The
wrapper exited with code 1 and captured all 32 rows together with the
failure. No timing campaign followed. The observed 9,771,663,360-byte
peak RSS covers both banks, plans and trusted diagnostics together.
[Qualification process](../../benchmarks/batch-082-first-layer-qual-process.json) ·
[Replayed qualification](../../benchmarks/batch-082-first-layer-replay.json)

The remaining useful comparison fixes the input ciphertext at the
complex gate, then separately checks the activation and the last
W2, real-extraction and fold boundaries, using the stock W2 path as
a same-basis control if the discrepancy first appears in W2. This
campaign supplies the observed bank geometry and a failed joint
numerical qualification. The two-P basis adds no independent
algorithmic novelty beyond the pinned library's native decomposition.

## Reproduction and gate checks

I ran the offline replay with its optional executable and source
checks using macOS ARM64 and Python 3.12.10. The Go 1.25.2 process
record binds the run UUID, child PID, exact command, build and source
hashes and `(launch, finish)` bracket to the archived result bytes.
The source revision is `8083cb2d60b0b33c0563d6fcee86d5d07c1d513f`
plus the recorded changed-source digest. The observer samples known
processes and records `reservation=false`. The finite replay checks
the failure contract and serialized inventory. I also exercised a
passing synthetic timing shape and rejected eleven targeted
mutations involving the cap set, key inventory, moduli, pairing,
order, nonfinite values, model error, metadata and observer binding.

~~~sh
python3 -m experiments.stories_first_layer_basis_replay --failure \
  --check-current-sources | diff - benchmarks/batch-082-first-layer-replay.json
~~~
