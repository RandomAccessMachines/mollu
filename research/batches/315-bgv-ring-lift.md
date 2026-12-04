# Batch 315 · The old retained radius fails at N8192

The four primes and plaintext modulus from B309 instantiate the
standard N8192 ring without prime replacement. Its native root
order is 16384, and `T = 147457` splits fully at that order.
The same retained Q prefix fails the live square on every fresh
masked request. Preserve the N4096 result and reject this
direct larger-ring adaptation at the original Q width.
[Frozen contract](315-bgv-ring-lift-spec.md) ·
[Native vectors](../../benchmarks/batch-315-bgv-ring-lift-raw.json.gz) ·
[Exact replay](../../benchmarks/batch-315-bgv-ring-lift-replay.json)

Both physical batching rows carry the same 4,096 public queries.
The independent workload width stays at 4,096 and the frames
carry all 8,192 positions. The unchanged ten scores, hidden values
and live contrast pass on the transparent reference and all three
masked draws. All use the original tags 118303 for the contrast
and 13568 for its square. The first numerical failure is the
degree-eight field square at the old retained prefix.

| Draw | Off-coset coefficients | Wrong field slots | Wrong recovered integers |
| --- | ---: | ---: | ---: |
| Transparent mixed | 0 | 0 | 0 |
| Masked synthetic | 2,206 | 8,192 | 8,192 |
| Masked mixed 0 | 1,945 | 8,191 | 8,191 |
| Masked mixed 1 | 102 | 8,192 | 8,192 |

Exact negacyclic squaring of each captured centered T-phase
reproduces the native reduced output coefficient by coefficient.
The masked quotients are nonzero and not divisible by T at every
wrapped coefficient. Removing the outer ciphertext-modulus wraps
from the model recovers every exact field product. The native
degree-eight phase matches that same algebra modulo the available
basis. The result isolates an insufficient centered radius on these
inputs and masks, rather than a changed score or tensor formula.

The largest sampled unreduced coefficient has magnitude
`335886606166375040206607123904`, compared with retained radius
`109619846846285692536182743040`. Covering eight times the
new peak by the same sizing rule selects the first compatible
prime `4773235761119233` at 53 bits. The rule fits these already
captured phases. It makes a testable prediction for a fresh larger
basis and provides no bound on new encryption draws.

The actual tight frames are 19,398,688 B for the request,
2,560,032 B for the original scores and 903,200 B for the
square. The 53-bit keep forecast changes the complete total
from 22,861,920 B to 23,563,360 B. There is no evaluation-key
bank, performance measurement or concrete security claim.

## Reproduction

Compiled source `48a5378fe836666dbf7315a16f09b111d3a00144`
used Go 1.25.2 on macOS ARM64. The binary SHA-256 is
`d5d98c5b7e46a5a4ad010d014047b8400d11b617c3323b5a0559e240757a7e92`.
The uncompressed raw SHA-256 is
`e7f86948e0aa3560e3698440247cb2107391ed1f855445ac06506a44e73b84e4`.
The empty mask is reproducible. The three masked cases use
fresh entropy and the same public input rows on reproduction.

```sh
python3.12 -B -S -m experiments.replay_b315_bgv_ring_lift --verify
```

To sample a new correctness run, use the pinned source and an
unused absolute output path in a local verification reservation.

```sh
check=$(mktemp -d "$PWD/.check/b315.XXXXXX")
revision=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner b315-ring-lift \
  --kind verification --cpu 1 --ram-mib 3400 --scratch-path "$check" -- \
  bash -euo pipefail -c 'go -C experiments/quantized test -mod=readonly -c -p=1 -o "$1/quantized.test" .
cd experiments/quantized
env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=3000MiB MOLLU_B315_SOURCE="$2" MOLLU_B315_OUT="$1/native.json" \
  "$1/quantized.test" -test.v -test.count=1 -test.run "^TestBatch315BGVRingLift$"' bash "$check" "$revision"
```
