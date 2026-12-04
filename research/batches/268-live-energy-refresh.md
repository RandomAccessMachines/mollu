# Batch 268 · Full live energy refresh fails at the sparse coefficient transform

The first downstream B265 refresh path fails in both layouts. Its
Q0 ring switch and traced lift preserve the observed encrypted
energy to tiny errors. The executed sparse CtS produces a large
error before modular reduction. The actual selected stock EvalMod
tracks its exported scalar polynomial near `1e-6` on the faulty
CtS inputs. The live inverse-RMS join remains unqualified.
[Frozen live contract](268-live-energy-refresh-spec.md) ·
[Independent review and replay](../reviews/batch-268-independent.md)

## What the finite stock screen establishes

Of 48 stock CosDiscrete and inverse combinations, 12 meet the
finite scalar sum gate. The selected degree-64, three-double-angle,
degree-seven inverse has worst sampled summed error `1.959875e-7`
over the exact public B265 charts and the tested carry and incoming
error endpoints. The shallower within-guideline profiles fail their
scalar tests. The full Q7 F48 chain in the live driver exposes
about 1,145 log2 units of QP on N16384, beyond the ordinary
430-bit ternary guideline. All passing geometries in the frozen
screen exceed it. This is a parameter sizing exclusion and does not
establish joint circular-key security for any profile.
[Stock screen](268-stock-refresh-screen.md) ·
[Published ordinary guidelines, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

## Three public-fixture diagnostic draws

The first driver stopped on a conservative EvalMod depth assertion.
The executed cosine has highest nonzero degree 62, with depth six.
The three doubles and inverse depth three give a Q9 output at
Q21 input. The static stock reservation places the StC input at
Q8. Preserve the raw assertion failure. The next run checks the
executed level and explicitly drops the unused limb at unchanged
scale. Both arms then reach StC and fail the `5e-4` live energy
gate. A third fresh draw keeps the same arithmetic and instruments
the trusted ring-switch and lifted phase boundaries.

| Third draw diagnostic | B, 32 real shards | C, packed shared-head |
| --- | ---: | ---: |
| B265 input energy worst error against its original model | `1.889e-4` | `1.925e-4` |
| Ring-up difference in original units | `3.963e-11` | `4.245e-11` |
| Traced even-phase difference modulo Q0 | `2.356e-12` | `2.365e-12` |
| Maximum odd traced coefficient, in Q0 units | `2.327e-12` | `2.331e-12` |
| CtS difference from the trusted traced lift | `0.0892810` | `0.0950587` |
| Native EvalMod difference from the exported scalar polynomial | `1.037e-6` | `9.871e-7` |
| Added error in the returned 4096 logical energy slots | `29.39921` | `30.33573` |

The sparse transform diagnostics inspect both coefficient halves
over all 8,192 physical CtS slots. The StC comparison reads the
declared 4,096 logical slots before returning to the smaller ring.
In the independent reconstruction, ideal CtS, Mod1 and StC starting
from the actual traced lift give less than `9.64e-10` added error
on either arm. Starting instead from the real CtS stage and applying
ideal Mod1 and StC gives errors `29.39849` and `30.33581`. Passing
the observed carry and radius checks therefore gives insufficient
evidence of preservation. The first observed large discrepancy is
inside the sparse CtS boundary. Its precise internal cause remains
open. [Trusted-stage raw](../../benchmarks/batch-268-live-attribution-raw.json) ·
[Phase reconstruction](../reviews/batch-268-independent.md)

The N8192→N16384 key is capped at Q0, and the N16384→N8192 key
at Q1. The latter has the embedded N8192 target and is issued only
on its realized prefix. Other bootstrap keys have explicit stage
caps. The issued wide bank occupies `4,461,476,141` serialized
bytes, from `4,461,166,592` coefficient bytes including both ring
switches. The prepared CtS and StC coefficient payloads occupy
`245,366,784` and `142,868,480` bytes. These are separate from
the B265 shared low-ring bank. The timed transport finding in
B265 concerns a smaller scope, before refresh. This batch records
diagnostic CPU intervals without comparative timing eligibility.

The consumer driver contains the B170 degree-15 inverse, paid
channel separation on C, public feature weights, capped down-switch
and final multiplication with the original residual. Its packed
join passes a separate synthetic ciphertext test at the expected
Q0 scale. Neither live arm reaches the inverse or join after its
failed energy gate. Close this single-group CtS profile. Use the
observed distinction between lift and transform to assess alternate
factorization, or move to a separately qualified coefficient-first
ingress with cheaper continuation. [B269 exact opportunity](269-periodic-rms.md)

## Reproduction

The archived native revisions are `80b27fc`, `9b81468` and
`40d8f4f`. Go 1.25.2 and Lattigo v6.2.0 ran on macOS 27.2.1
ARM64. Each run is one independent pair on a shared realized bank.
The raw files bind their executable hashes, scalar profile and
fixtures. A live reproduction expects the documented gate failure.

```sh
python3.12 -B -m experiments.replay_b268_live_normalization --verify
out="$(mktemp -d "$PWD/.check/b268-live.XXXXXXXX")"
export MOLLU_B268_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B268_PROFILE="$PWD/benchmarks/batch-268-live-normalization-profile.json"
export MOLLU_B268_NATIVE_RECEIPT="$out/native.json"
export MOLLU_B268_B170="$PWD/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B268_FIXTURE="$out/fixture.json"
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$MOLLU_B268_FIXTURE"
python3.12 -B tools/research_resources.py run --owner b268-recheck --kind experiment \
  --cpu 2 --ram-mib 16000 --scratch-mib 400 --wait-seconds 60 -- \
  env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=10000MiB go -C experiments/quantized \
  test -p=2 -count=1 -v -run '^(TestBatch268PackedRMSJoin|TestBatch268LiveEnergyNormalization)$'
```

[Depth failure log](../../benchmarks/batch-268-live-depth.log) ·
[Energy failure log](../../benchmarks/batch-268-live-energy.log) ·
[Attribution log](../../benchmarks/batch-268-live-attribution.log)
