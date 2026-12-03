# Batch 171 · Shared-power projection through the same RMSNorm

Frozen 2026-12-03 KST before full-ring evaluation. B168's
polynomial, exact split, integer lift, and 16-product schedule
stay fixed. Use the same physical output at Q6 as the tuned
B170 composed ordinary CKKS control, then apply the identical
encrypted skip, Hermitian energy, P15 inverse root, and trained
gamma suffix. Preserve all B170 intermediate contracts and
the original `5e-4` projection, `5e-4` fitted RMS complex,
`2e-3` model RMS component, and `5e-4` guard magnitude gates.
The complete output is level 0 and scale `2^34` with 2,048
declared scalar features on each packet.

Use N=16,384, the exact tuned B170 Q/P (shared arm removes
only Q14 at parameter construction), 8,192 physical slots,
and the unchanged B132/B154 request fixture. Give both arms
the same realized secret, the exact same encrypted skip, and
the exact same Q6 terminal and Q5 additional energy keys
inside each block. The high-prefix evaluation keys are issued
at each arm's true cap. Separately encrypt the same Q/K/value
words at each arm's levels and prescribed scales. Each
recorded bank carries only the selected arm's required material.
Use fresh key draws and retain the two profiles' real exposure.

Run one correctness pilot on both arms. On success, run four
fresh diagnostic key blocks in composed, shared; shared,
composed; composed, shared; shared, composed order. Each arm
executes one disjoint public-fixture warmup and
one measured packet of 32 independent two-token pairs. Keep
`GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB`, use an exclusive
local reservation for the paired campaign, and record Prune's
coordination. The driver is diagnostic without the current
bound observer. Timers cover one complete projection, residual
and RMS chain, with operation tracing and checkpoint retention
in both arms. Exclude public coefficient preparation, hashing,
key/input issuance, and trusted decryption from the online
span. Key generation, request bytes and allocation volume are
separate fields. Report paired whole-CPU ratios and absolute
differences. A diagnostic practical win requires improvement
in every key block and median ratio at most 0.95.

The preregistered serialized key geometry is 308,829,518 B
composed and 278,943,086 B shared. The requests are predicted
as 17,828,692 B and 17,566,532 B. Both predict a 262,462 B reply.
The lower cap on the three dot rotations still covers their
Q5 use in the suffix. The actual resident set and concrete
security are different obligations from these byte counts.
Keep any first failure and diagnose only its causal stage
before a separately declared experiment.

[Frozen projection](168-shared-weighted-spec.md) ·
[Paid encrypted successor](170-projected-residual-rms.md)

## Outcome

The N512 offset regression preserves the scale schedule at Q0
and Q6 and rejects a value operand below its required level.
The native full-ring pilot and all sixteen campaign evaluations
passed through the actual encrypted residual and RMSNorm. Code
and artifacts agree on the exact ordered basis, paired input
manifest and both profiles' physical layouts. Each matched
warmup and packet reused the exact same encrypted skip. The
six small Galois keys were byte-identical within each key block.
The three high-prefix rotation identities and the relinearization
key also have low-level consumers, with independently issued
material at each arm's actual cap. Both use the same suffix code.

| Whole paired diagnostic cut | Composed | Shared powers |
| --- | ---: | ---: |
| Median CPU | 922.110 ms | 838.739 ms |
| Median projection CPU | 766.575 ms | 683.847 ms |
| Median residual and RMS CPU | 154.748 ms | 154.892 ms |
| Serialized key bank | 308,829,518 B | 278,943,086 B |
| Serialized requests | 17,828,692 B | 17,566,532 B |
| Reply | 262,462 B | 262,462 B |
| Median online allocation volume | 121,476,116 B | 145,819,704 B |
| Maximum projection component error | `2.98014e-4` | `3.01028e-4` |
| Maximum fitted RMS complex error | `7.57406e-6` | `1.12784e-4` |
| Maximum original-model RMS component error | `6.94168e-4` | `7.03737e-4` |

The four CPU ratios were 0.913315, 0.907089, 0.968412 and
0.910420. The paired median ratio was 0.911867 and the paired
median difference −81.2665 ms. Both order strata favor shared
powers. The paired median projection difference was −81.0735 ms
with +0.128 ms for the common suffix. The full evaluator saves
one rescale and executes one more ciphertext multiplication.
The common suffix takes about the same time and dilutes the
projection-only improvement measured in B168.

The actual serialized key saving is 29,886,432 B, or 9.68%.
The coefficient saving is 29,884,416 B. One fewer net request
limb saves 262,160 B including its length. The allocation
volume increases about 20.04% and peak residency is unmeasured.
The shared fitted error is larger and remains below the same
gate. These are sampled precision and diagnostic CPU results.
The maximum exposed QP sizes are approximately 569.2208 and
535.2203 bits. The joint key transcript, uniform precision,
full-model generation and GPU execution remain open.

The compiled worker is `ff9e111` with offset core `13fecc8`.
The Prune lead acknowledged a 90-second hold through Herdr.
The run took 22.11 seconds under exclusive cooperative lease
`32f69652-dc7e-475b-b1dc-a8c73564f162`. The driver does not bind
the process observer used by the confirmed refresh campaigns.
The replay checks actual pairing, geometry and recorded gates,
without executing a fresh encrypted workload.
The complete local `tools/verify.sh` and pinned Nanoda gates
passed on macOS arm64 with Lean 4.29.1, Go 1.25.2 and Python
3.12.10 with NumPy 2.3.5. The gate includes the prior theorem
interfaces, the axiom audit, 72 Python tests and both Go suites.
[Pilot](../../benchmarks/batch-171-shared-rms-pilot-raw.json) ·
[Paired raw](../../benchmarks/batch-171-shared-rms-diagnostic-raw.json) ·
[Archive replay](../../benchmarks/batch-171-shared-rms-replay.json) ·
[Independent review](../reviews/batch-171-independent.md)

## Reproduction

Use Go 1.25.2, Lattigo v6.2.0 and the archived public fixture.
Compile before reserving a local CPU timing window. Run from
the repository root with a fresh receipt path.

```sh
python3 -B -m experiments.replay_shared_rms \
  | diff - benchmarks/batch-171-shared-rms-replay.json
root="$PWD"
mkdir -p "$root/.check"
out="$(mktemp -d "$root/.check/b171-repeat.XXXXXXXX")"
python3 tools/research_resources.py run --owner b171 --kind build --cpu 2 --ram-mib 4096 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -c -o "$out/quantized.test"
cd experiments/quantized
python3 "$root/tools/research_resources.py" run --owner b171 --kind measurement --exclusive \
  --cpu 2 --ram-mib 6144 --wait-seconds 30 -- \
  env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
  MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B154_FIXTURE="$root/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B170_FIXTURE="$root/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B171_MODE=diagnostic MOLLU_B171_RECEIPT="$out/diagnostic.json" \
  "$out/quantized.test" -test.run '^TestBatch171SharedRMS$' -test.count=1 -test.v
```
