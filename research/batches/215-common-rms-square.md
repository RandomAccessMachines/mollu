# Batch 215 · Reuse one realized square across the four scalar inverse factors

The shared square replaces three relinearized ciphertext products in the scalar P8 inverse. It preserves the seven rescales, ordered basis, and **1,430,310,630 B** serialized key bank from the B210 scalar worker. It reproduced all 60 inverse checkpoints and all 15 successor checkpoints bit for bit on the transparent wrap fixture and the three original masked packets from B210 draw zero. The actual unchanged trained MLP suffix ran from the candidate output. The worst final complex error stayed `4.9205233e-4`, and the maximum normalized inactive magnitude stayed `1.0397915e-5`. This qualifies the rewrite on the tested block with the existing output gates. Full-pipeline comparative runtime remains unmeasured. [Frozen contract](215-common-rms-square-spec.md) · [Native result](../../benchmarks/batch-215-common-rms-square-raw.json) · [Replay](../../benchmarks/batch-215-common-rms-square-replay.json)

## Exact native correspondence

The existing Lattigo scalar receiver adds a constant polynomial `k_i` to the body of the energy ciphertext after retagging at the root scale. It leaves the mask fixed. The actual four encoded shifts are `20882667926`, `9135622440`, `−5720034772`, and `−15817971802`. The replay independently reconstructs the 128-bit root, squared and correction scales from the realized Q primes and the frozen binary64 factorization. It checks signed rounding with exact rationals and exhausts 4,312 modular body/mask and gadget-output boundary cases at the eleven active primes. The Go differential extracts the realized offset by inverse NTT and checks the constant pattern in every limb. Each `k_i²` exceeds 64-bit unsigned range. The candidate uses exact arbitrary-size integers for `2 k_i` and `k_i²` and reduces them under each modulus. [Reference and phase replay](../../experiments/replay_b215_common_rms_square.py) · [Native differential](../../experiments/quantized/stories_b215_common_rms_square_test.go)

If the native gadget product contributes `(g0,g1)` from the unchanged degree-two word `c1²`, the shifted native output is `((c0+k_i)²+g0, 2(c0+k_i)c1+g1)`. The candidate forms `(c0²+g0, 2c0c1+g1)` once, then adds `2 k_i(c0,c1)+(k_i²,0)`. This agrees over each residue ring before rescale and preserves the existing product scale and metadata. Lean proves equality of both components under an arbitrary fixed correction on the quadratic word. The native interface uses one fixed level, deterministic relinearization on a shared realized key and the direct NTT convention for a constant. Rescale, correction and the upper products receive the same coefficient words. The transparent and masked tests supply sampled backend correspondence. [Lean theorem](../../Mollu/ShiftedSquare.lean) · [Pinned relinearizing square](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go) · [Pinned constant codec](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/scaling.go)

| Operation or material per packet | Stock scalar P8 | Shared square |
| --- | ---: | ---: |
| Q10 relinearized ciphertext squares | 4 | 1 |
| Whole inverse relinearized ciphertext products | 7 | 4 |
| Rescales | 7 | 7 |
| First-round scalar root additions | 4 | 0 |
| First-round two-component integer multiply-adds | 0 | 4 |
| First-round constant body additions after the shared square | 0 | 4 |
| Shared serialized evaluation bank | 1,430,310,630 B | 1,430,310,630 B |

The three omitted Q10 key visits represent 207,618,048 B when each active one-P singleton row's coefficients are counted for each application. This is modeled work at the original cap, independent of DRAM traffic and storage. The implementation still copies the common square for each factor and performs the two-component integer work. The parent P15 and scalar B210 comparisons keep their original scope. B179/B183 and B189 changed dot-rescale placement. B202/B203/B205 changed inverse degree or the active consumer contract. B207/B209 resolved the scalar receiver. B215 preserves the fixed fitted inverse and every consumer contract. Its contribution is reuse of a native relinearization on realized ciphertext coefficients. [B183 early-fold result](183-b179-holdout.md) · [B189 mixed-fold result](189-mixed-fold.md) · [B203 inverse contract](203-consumer-rms.md) · [B209 receiver](209-scalar-metadata.md) · [B210 minimal deployments](210-isolated-first-block.md)

## Independent observation correction

The reviewer found that the first receipt hashed the pre-correction receivers a second time after the scalar addition. The code already used the correct new receivers for each upper product and the final release. Reject that receipt for the affected checkpoint claim and retain its bytes. The one-line observation patch records the actual corrected receivers. The verification repeated once on the exact same donor ciphertexts and keys. All 16 nonzero correction fingerprints changed, and the earlier fingerprints, upper tree, successor and decoded gate evidence stayed identical. The replay rejects a stale correction digest even when both compared arms carry the same stale value. [Rejected observation](../../benchmarks/batch-215-common-rms-square-observation-rejected.json) · [Corrected receipt](../../benchmarks/batch-215-common-rms-square-raw.json)

## Reproduction

Frozen protocol `3a64248`. The recorded Go runs used `7eaa904` and observation-only correction `535ad934660a7bfbf4174cbc294ac499eca1412d`. Corrected executable SHA-256 `de11af29c0ac4a8e49228e7cb28feb4bdcd5dfe6e87ee01ec92fbc0fe12e2544`. Corrected raw SHA-256 `1ef406c361657e6b2b50a0fd84c27988378dbbcc0793872c54be296e408c95c2`. Go 1.25.2 and Lattigo 6.2.0 ran on Apple M1 Max macOS 27.2.1 arm64. Ordinary verification leases `ad6bd407-0caf-489a-ad77-6f03b4bacf65` and `c5dc4073-59a9-4c95-a25a-48aedbe81b75` provided two CPUs and 6,144 MiB requested RAM. Both checked the same native secret and released key family from B210. [Go completion log](../../benchmarks/batch-215-common-rms-square.log) · [B210 donor and provenance](../../benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/campaign.json)

```sh
python3.12 -B -m experiments.replay_b215_common_rms_square \
  | diff - benchmarks/batch-215-common-rms-square-replay.json

lab="$PWD"
scratch="$(mktemp -d)"
python3 tools/research_resources.py run --owner b215-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly -c -o "$scratch/quantized.test"
export MOLLU_B203_FIXTURE="$lab/benchmarks/batch-203-consumer-rms-fixture.json"
export MOLLU_B170_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json"
export MOLLU_B174_FIXTURE="$lab/benchmarks/batch-174-paired-first-layer-fixture.json"
export MOLLU_B154_B089="$lab/benchmarks/batch-089-two-token-lut.json"
export MOLLU_B174_CHECKPOINT=/path/to/stories260K.bin
export MOLLU_B215_DONOR="$lab/benchmarks/batch-210-isolated-first-block/8be33bfd-f5e5-41ea-b78d-cba337cc8bc6/campaign.json"
export MOLLU_B215_PRIVATE=/path/to/private/b210-issued-bank-and-checkpoints
export MOLLU_B215_RECEIPT="$scratch/b215.json"
cd "$lab/experiments/quantized"
python3 "$lab/tools/research_resources.py" run --owner b215-check --kind verification \
  --cpu 2 --ram-mib 6144 --wait-seconds 90 -- env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=4000MiB \
  "$scratch/quantized.test" -test.run '^TestBatch215CommonRMSSquare$' -test.count=1 -test.v
```

Fresh native execution may supply the public receipt and private files from a compatible newly issued B210 correctness qualification. The published artifact replay pins the original eligible donor. The next discriminating comparison would change only the inverse schedule in separately loaded scalar P8 workers and measure the whole block under a new reserved protocol. The existing key footprint and security qualifications still apply. [B210 reproduction](210-isolated-first-block.md#reproduction)
