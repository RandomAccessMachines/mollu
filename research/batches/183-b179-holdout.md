# Batch 183 · The fixed B179 schedule misses held-out qualification

The B179 lower-cap route failed the unchanged all-slot complex gap gate on the domain-edge cohort. On the same public inputs and compatible realized keys, the composed control passed all three cohorts. The lower-cap seed-174 cohorts and all first-block tails passed their sampled gates. Keep composed CKKS as the reference, close the fixed all-early K=16 configuration for this contract, and leave the smaller-bank result as a storage measurement. The first block completed all six arm-packet evaluations. The preregistered rule stopped before issuing a second key block. [Protocol](183-b179-holdout-spec.md) · [Native receipt](../../benchmarks/batch-183-first-block-holdout-raw.json) · [Replay](../../benchmarks/batch-183-first-block-holdout-replay.json)

| 32-pair cohort | Composed max complex gap | Early max complex gap | Early projection component | Early fitted final-layer complex |
|---|---:|---:|---:|---:|
| Seed-174 A | `3.4845112e-6` | `9.1797732e-6` | `2.8487903e-4` | `3.2120807e-4` |
| Seed-174 B | `3.2016282e-6` | `9.9848853e-6` | `3.0781744e-4` | `3.6676750e-4` |
| Domain edges | `3.6271304e-6` | **`1.0328797e-5`** | `2.9332860e-4` | `3.0818510e-4` |

The failing native slot is 1911, replica zero, feature 7, head 3, on token pair `(32,477)`. Its signed F40 gap is 1,428,903,542,586 and the head radius is 16. The exact normalized gap is about `0.08122376258`. Native decryption gives `0.08123129526 - 7.06702235e-6 i`. The real residual is `7.53267813e-6` and the complex magnitude exceeds the `1e-5` gate by 3.29%. The pair was selected for its public upper RMS guard energy. Its failing gap is well inside the head's polynomial interval. The passing final layer does not remove the failed upstream contract. This comparison locates the failure before the nonlinear tail. It uses distinct scale-specific composed and early input encryptions. It supplies no same-product attribution of the holdout error to one rotation or rounding step. [B176 same-product diagnostic](176-dot-rounding.md) · [Bound witness](../../benchmarks/batch-183-first-block-holdout-replay.json)

## Public feasibility and codec

The two holdout packets retain all 64 ordered seed-174 pairs. The edge packet was locked separately from 1,269 unseen pool rows using the specified score ordering, before native key issuance. Three known SwiGLU radius violations were excluded from the edge pool and recorded. The selected edges reach a normalized F40 magnitude of `0.983413`, fitted gate magnitude of `5.495552`, and fitted guard energy range of `0.047140–0.210866`. The clear generator recomputes the original warmup as a consistency check. Its F20/F13 inputs and F40 identities are exact integers. Its checkpoint and fitted references are binary64, with a regeneration tolerance of `2e-11` absolute. [Locked fixture](../../benchmarks/batch-183-first-block-holdout-fixture.json) · [Clear generator](../../experiments/stories_b183_holdout.py)

The actual distinct-pair edge packet's codec-only peak is `1.9781844e-5`, below the original `5e-5` allowance. To exercise the existing B179 helper's separate codec stress layout, the B183 runner fills every query lane with the cohort's first row. The repeated edge pair `(6,298)` gives `5.7433280e-5` in feature 20 and misses that additional check. B183 does not encrypt that repeated layout. The replay reconstructs both codec cases from the explicitly weighted coefficient scales and an independent degree-512 canonical embedding for the public period-256 coefficients. These numerical checks use ideal powers. The frozen encrypted gap failure decides the outcome even if the repeated-row codec diagnostic is set aside. [Public codec witnesses](../../benchmarks/batch-183-first-block-holdout-replay.json)

## Storage and decision

The measured serialized banks are **1,624,303,966 B** for composed and **1,539,366,526 B** for early. The three Q18 rotations preserve the retained Q and P coordinates of the actual Q19 parents. Compatible remaining keys and each encrypted skip are identical within the paired block. The serialized saving stays **84,937,440 B (5.23%)**. This correctness run gives no comparison of loaded memory, latency, transfer time, or joint security. The sampled failure remains an obligation for this particular scale and early-fold configuration.

If continuing this mechanism, use a separate preregistration for a single mixed schedule at the original B177 K=64 and value scale. Perform the first fold at the full product scale with its Q19 key, then rescale and execute the remaining two folds using Q18 keys. The first fold is followed by two additions of rotated results, so bounding its injected error matters to the total. A same-product comparison against fully delayed B177 can separate the scale placement from key and fixture randomness. That schedule forecasts 1,560,338,734 B in the existing geometry. Early K=16 remains closed and B183 provides no tuning set for that experiment. Use independent prospective fixtures.

## Verification and reproduction

Base `1d27119a5ad8f0ca84fe4b73b8b1b2ddc8f1cc37`, protocol `5be9162d70b2e2138da949ac3383a2005c12203b`, frozen public fixture `e0c989f`, native source `51c3a7a2a2dd01a74e440b534eebe7c7eb0f7817`. The original B179/B177 compiled leaves are unchanged. The native binary SHA-256 is `930c1313957e9feb9157837e95fb44c6463fb43ba47ab8adec4786cbc80b9762` and the raw receipt SHA-256 is `607abca2f0e132985e242945ccbce7f8a875581252d20610a714b24363993858`. The fixture SHA-256 is `36705c039ff9247edbfdc8091652030d8afa3f1343cbc4bbccc7dcb609738976`.

Go 1.25.2 and Lattigo 6.2.0 ran on macOS 27.2.1 arm64, Apple M1 Max. The ordinary native lease was `cea49c63-b972-43dc-baa7-a7d0eb52d394`, with two CPU slots, 6,144 MiB requested RAM, and GOMEMLIMIT=4000MiB. The native command exits nonzero after writing the expected rejection. The evidence replay verifies shapes, ancestry, exact gap indexing and every numerical gate. Independent Verification reproduced the locked fixture and checked the failure witness. No native timing comparison or new formal-security result was attempted.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
export STORIES260K_CHECKPOINT=/path/to/stories260K.bin
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.replay_b183_holdout --checkpoint "$STORIES260K_CHECKPOINT" \
  | diff - benchmarks/batch-183-first-block-holdout-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
allocator="$lab/tools/research_resources.py"
python3 "$allocator" run --owner b183-build --kind build --cpu 2 \
  --ram-mib 4096 --scratch-mib 1024 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -c -o "$scratch/quantized.test"
cd experiments/quantized
export GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B170_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B174_FIXTURE="$lab/benchmarks/batch-174-paired-first-layer-fixture.json"
export MOLLU_B174_CHECKPOINT="$STORIES260K_CHECKPOINT"
export MOLLU_B179_STAGE_PILOT="$lab/benchmarks/batch-179-early-dot-scale-raw.json"
export MOLLU_B183_FIXTURE="$lab/benchmarks/batch-183-first-block-holdout-fixture.json"
export MOLLU_B183_RECEIPT="$scratch/holdout.json"
python3 "$allocator" run --owner b183-holdout --kind experiment --cpu 2 \
  --ram-mib 6144 --scratch-mib 256 --wait-seconds 90 -- \
  "$scratch/quantized.test" -test.run '^TestBatch183B179Holdout$' -test.count=1 -test.v
```

A fresh invocation reissues cryptographic randomness. It contributes a new experiment, distinct from verifying the archived decision.
