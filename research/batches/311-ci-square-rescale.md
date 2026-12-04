# Batch 311 · Diagnose the CI square refusal

Keeping B310's extra limb removes the last componentwise rescale from
the output path. Three distinct losses remain visible in the controlled
comparison. The mixed request exceeds the centered constant coefficient's
capacity before that rescale. The synthetic request fits that capacity
and exceeds the square gate because its contrast is imprecise.
The final componentwise rescale adds a much larger residual in both.
These tests close the original profile and the same-profile no-drop
variant for this release contract. [Frozen comparison](311-ci-square-rescale-spec.md) ·
[Raw outcomes](../../benchmarks/batch-311-ci-square-rescale-raw.json.gz) ·
[Exact replay](../../benchmarks/batch-311-ci-square-rescale-replay.json)

## Same-ciphertext comparison

Use B310's selected N4096 CI basis, two original drops, public bias
centers and actual scale tags. Each draw produces one degree-eight
square at Q1, already adjusted by the same public square center.
Project the ten original outputs to Q0 as before. Send one copy of
the square at Q1 and round the components of a second copy to Q0.
The trusted phase-first reference rounds only the decrypted Q1 phase.
The transparent input has zero masks and no fresh encryption error.
The three other rows use separate fresh keys. All original score and
live contrast gates pass. Table entries are maximum absolute complex
error in squared integer-score units.

| Draw | At Q1 | Trusted phase-first Q0 | Native Q0 |
| --- | ---: | ---: | ---: |
| Transparent mixed | 2,097,151.85 | 2,097,151.85 | 2,097,151.85 |
| Masked synthetic | 215.17 | 215.17 | 199,287,798.15 |
| Masked mixed 0 | 2,097,359.93 | 2,097,359.93 | 194,402,987.43 |
| Masked mixed 1 | 2,097,220.37 | 2,097,220.37 | 206,216,153.76 |

Every mixed slot fails the strict half-unit gate in every arm.
The synthetic Q1 and phase-first outputs each fail 547 of 4,096
slots. The native synthetic Q0 output fails all slots. Synthetic Q1
decoding agrees with squaring the actual decoded contrast to within
`9.08e-8`. Its remaining error precedes the final component rounding.
The mixed Q1 readout differs from that direct decoded square by one
whole scalar period, approximately `2,097,151.84753`, in all three
draws including the transparent one. The B310-selected public
synthetic panels could both fit while the fixed mixed reply does not.

The mixed target mean after public centering is `−4753390049/4096`.
At the exact Q1 scale the allowed centered constant coefficient
permits only about `1,048,575.924` of mean magnitude. The gap is
approximately `111,919.694`. The Lean example forces one real error
of at least half a unit under the declared ideal CI mean law. The exact
replay recomputes the required mean from learned integer references.
The executable observations and the conditional theorem are separate.
[Frozen statement](311-ci-square-mean-spec.md) ·
[Kernel-checked example](../../experiments/ReferenceCISquareHeadroom.lean)

## Exact component and phase accounting

For retained prime \(q\), last prime \(r\), phase \(U\), and
\(\rho_i\) the centered last-prime coefficient residues of the
nine components, Lattigo's centered drop satisfies
`r · phase(C_drop) = U − Σᵢ ρᵢsⁱ mod q` on the tested words.
The Go checker verifies the individual quotient congruences for
all 147,456 component coefficients. The archived arrays verify
the two phase quotient equations at all 16,384 coordinates.
Every low coefficient changed relative to the phase-first result
in each masked run. The transparent run has no such difference.
The exact replay verifies the modular identities without treating
a wrapped centered difference as a raw integer norm or a
uniform decoded-error bound. The trusted comparison requires
the actual phase and provides no public correction algorithm.
[Pinned native rounding step](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go#L101-L121)

The Q1 square frame uses 502,304 B versus 267,296 B at Q0. Both
have the same 12,910,624 B request and 1,484,832 B original-score
reply. No evaluation keys are used. No performance interval was
reserved or measured. The supported next intervention has to buy
both contrast precision and actual centered square headroom.

## Reproduce

The archived native run used compiled source
`ae2f4ca4ef6da9adeeae8a01ef11a547024bdef3`, Go 1.25.2 on macOS
ARM64, and binary SHA-256
`3c4844938ed0950dc0856d2b48773296b8f7338cde335161242378f529c5ad3f`.
The uncompressed raw SHA-256 is
`542702b46141aa1fa920498dfd36bdc8563420e64cd0dfe0f169dc1e1f4dd2ed`.
Fresh cryptographic draws are sampled again on reproduction. The
content-bound replay checks the captured draws.

```sh
python3.12 -B -S -m experiments.replay_b311_ci_square_rescale --verify
source tools/lean-env.sh
lake env lean experiments/ReferenceCISquareHeadroom.lean
```

To sample new draws, build and run from the pinned source revision.
Use an unused absolute output path. The terminal status distinguishes
a complete diagnostic from an incomplete test. A completed diagnostic
can contain numerical refusals by design.

```sh
check=$(mktemp -d "$PWD/.check/b311.XXXXXX")
revision=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner b311-ci-square \
  --kind verification --cpu 1 --ram-mib 2800 --scratch-path "$check" -- \
  bash -euo pipefail -c 'go -C experiments/quantized test -mod=readonly -c -p=1 -o "$1/quantized.test" .
cd experiments/quantized
env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB MOLLU_B311_SOURCE="$2" MOLLU_B311_OUT="$1/native.json" \
  "$1/quantized.test" -test.v -test.count=1 -test.run "^TestBatch311CISquareRescale$"' bash "$check" "$revision"
```
