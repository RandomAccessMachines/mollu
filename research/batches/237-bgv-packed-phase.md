# Batch 237 · BGV reply errors first appear at packing wrap

The original BGV phases had zero off-coset field residues both
before and after their final ordinary drop. Packing created the
first observed incorrect residues. Width two passed the extrema
and pilot frames on one matched key block. Widths four and eight
failed both. Their observed packing wrap terms reproduce all
wrong released scores, while the unwrapped integer sums release
exactly. Keep width two as a sampled candidate and reject wider
packing for the fixed geometry.
[Frozen scope](237-bgv-packed-phase-spec.md) ·
[Native record](../../benchmarks/batch-237-bgv-packed-phase-raw.json) ·
[Exact witness replay](../../benchmarks/batch-237-bgv-packed-phase-replay.json)

## Actual drop and coefficient phases

The B236 classifier and keyless context use degree 4,096, plaintext
prime 147,457, and ordered q primes 9,007,199,254,429,697 and
9,007,199,254,364,161. For each frame, fork the original second
layer before its ordinary drop, with the real pre-drop scale one.
The ordinary output scale is `q1⁻¹ mod T = 114660`. Verify
204,800 component quotients and 40,960 complete selected and
ambient degree-four phases in each frame. The 35,840 coefficients
off the stride-eight subring all have zero field residue at both
stages. No original drop phase argument wraps. The original
hidden state and all original 5,120 scores are exact in each frame.
[Pinned B236 prototype](../../experiments/quantized/two_stage_packed_reply_test.go) ·
[B237 diagnostic](../../experiments/quantized/two_stage_b237_bgv_packed_phase_test.go)

For a centered T-scaled two-limb phase `A`, lift each ciphertext
component's centered dropped remainder and form its degree-four
phase `ρ` under the actual receiver. Its unscaled integer norm is
at most `((q1−1)/2) Σ_(j=0)^4 4096^j`, below `q0q1/2`, using
`|s_i|≤1`. Exact decryption of the re-embedded remainders recovers
this `ρ`. The exact integer quotient is `(A−Tρ)/q1`. Centering
that quotient at q0 agrees with the observed terminal T-scaled
phase coefficient. The probe checks the realized words. The
scope is the original ciphertext and the frozen remainder model.

In a packed lane let `U` be the unwrapped signed sum of all its
terminal T-scaled phase coefficients. Write `U=center_q0(U)+wq0`.
The packed coefficient's field deviation is the off-coset term
in `U` plus `−wq0` modulo T. Both receive the same subsequent
scale inversion. A multiple of T can have a large integer
magnitude and contribute to `w` while contributing zero to the
unwrapped field sum. This is what happens here. The width-eight
packed ciphertexts and decoded columns match the existing B236
path bitwise and numerically, respectively.

| Width | Reply objects | Serialized reply | Selected wraps, extrema / pilot | Wrong scores, extrema / pilot |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 5 | 678,432 B | 0 / 0 | 0 / 0 |
| 4 | 3 | 407,072 B | 3 / 1 | 1,536 / 1,024 |
| 8 | 2 | 271,392 B | 18 / 22 | 4,096 / 4,608 |

All modes retain degree four and the one-prime output. The original
reply has ten objects and 1,356,832 B. Each nonzero selected error
has only a wrap contribution. Decomposing and decoding the full
field arguments reproduces the recorded score counts. In the
width-four pilot witness, class zero coefficient 160 has unwrapped
sum 5,245,410,227,061,439 and centered output −3,761,789,027,368,258.
Exactly one q0 was subtracted. The normalized coefficient residue
changes from 107,541 to 57,377. Undoing the actual BGV scale gives
the error `68,355·Y^160`, nonzero at every split root. This causes
512 class-zero misses and another 512 through the joint last-score
subtraction. All contributing original coordinates and the actual
drop quotients are archived. Full-array maxima and a positive
width-two headroom margin were outside the frozen receipt.

## Decision and reproduction

Width two approximately halves the measured serialized reply on
these two frames. The key draw remains one independent unit and
there is no unconditional wrap budget. Use width two in a later
qualification only with fresh held-out evidence and an explicit
selected phase margin. A separate possible way to lower terminal
phase growth is to move part of the modulus drop ahead of the
degree-four tensor, rederive the BGV scale, and compare it through
the actual classifier and release. The present diagnosis makes
packing headroom a discriminating endpoint for that test.

The native diagnostic executed once on Apple M1 Max macOS ARM64,
Go 1.25.2 and Lattigo 6.2.0 under ordinary one-CPU allocator lease
`2c47724a-d5c7-42f3-199561f731a7`. Its source is
`4460318ffe29e03d52139f949416541029f60c11`, executable SHA-256
`891d5ed4dcac92b14c40228d15c1cc46c823886fb59497f1ed50eb56462cf9d9`.
The sole key draw used fresh entropy. The completed diagnostic
records the two wider accuracy failures separately from execution
success. The existing B236 coefficient-basis and imaginary-convention
tests passed on the same executable. The exact replay rejected
mutations of a witnessed wrap and remainder phase. There is no comparative timing, peak-memory measurement,
or matched-security conclusion from this run.
[Native log](../../benchmarks/batch-237-bgv-packed-phase.log)

```sh
lab=$PWD
out=$(mktemp -d)
python3 tools/research_resources.py run --owner b237-build --kind build \
  --cpu 1 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
  env GOMAXPROCS=1 go -C experiments/quantized test -p=1 -mod=readonly -c -o "$out/quantized.test"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized &&
  python3 "$lab/tools/research_resources.py" run --owner b237-native --kind verification \
    --cpu 1 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
    env GOMAXPROCS=1 GOGC=100 MOLLU_B237_SOURCE="$source_rev" MOLLU_B237_RECEIPT="$out/native.json" \
    "$out/quantized.test" -test.run '^TestBatch237BGVPackedPhase$' -test.count=1 -test.v)
python3.12 -B -m experiments.replay_b237_bgv_packed_phase --verify
```
