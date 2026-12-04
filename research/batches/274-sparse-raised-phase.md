# Batch 274 · Sparse CtS recovers the paid RMS coefficients, with wide dense carries

The B271 paid producer reaches the two coefficient halves through native dense ModUp, raised Trace and one sparse CoeffsToSlots factor at N=8,192. Both layouts match the declared bit-reversed coefficients within `3.80e-8` in q0 units across every physical decoded slot. The dense carries exceed the B272 scalar contract, so the degree-15 functional result cannot be used on these lifts. Preserve the phase correspondence and close the dense path at the current polynomial gate. [Frozen profile](274-sparse-raised-phase-spec.md) · [Native raw phases](../../benchmarks/batch-274-sparse-raised-phase-raw.json) · [Exact replay](../../benchmarks/batch-274-sparse-raised-phase-replay.json)

## Chained ciphertexts and raised phase

The scout generates fresh B265-format encrypted inputs under the paid B271 producer and reuses its actual residual and coefficient-energy path. It keeps the exact ordered q0, q1, q2 and P0 bases, with no ring switch. Both encrypted producer outputs pass the B271 gates under the unchanged prepared and model references. The strict `2^51` tag is applied to the admitted energy clone. ScaleDown returns the same `2^52` scale as B271. Choosing log scaling factor 55 and ratio eight makes `F/R` equal to that actual scale and eliminates the extra ModUp multiplier. No fresh encryption or owner recomputation supplies the next ciphertext. The original energy's native fingerprint agrees before and after the scout.

For the reference, lift both actual Q0 component arrays with stock dense ModUp's `>= floor(q0/2)` branch. Decrypt them in the raised basis and extract exact signed integers. At multiples of 256 the ideal normalized trace retains those exact values; elsewhere it vanishes. Every retained ideal lifted coefficient differs from its actual incoming Q0 principal by exactly a multiple of q0. The native trace reintroduces small errors both on and off that support. The receipts preserve the full actual traced phase and independently indexed ideal active coefficients. Diagnostic trusted phase values are for this ephemeral public fixture.

| Layout | Max native trace error on support / q0 | Max error off support / q0 | Dense carries | Outside `[-16,16]` |
| --- | ---: | ---: | --- | ---: |
| B, paired shards | `3.921891e-12` | `2.970846e-12` | −49 to 35 | 12/32 |
| C, shared-head two-cut | `2.399414e-12` | `4.678313e-12` | −49 to 47 | 16/32 |

The high trace is part of the path. The input's small off-support principal errors from B271 did not establish anything about raised carries before tracing. [B269 exact obstruction](269-periodic-rms.md#why-the-high-trace-remains) · [B272 scalar domain](272-fused-inverse-spec.md)

## Native transform and price

The one-factor stock matrix uses `LogSlots=4`, `RepackImagAsReal`, q2 at the only matrix rescale and the stock rotation grouping. Its public gain is `0x1.000000002ep-03`, agreeing with `2^52/q0` at the represented precision. The non-evaluated constructor StC scaffold requires only rotations already needed in this scout. CtS returns one Q1 degree-one ciphertext at scale `2^52` with four-bit slot metadata. The trusted comparison sets a copy to full dimensions and checks both 16-coefficient halves at indices `256 bitReverse4(i mod 16)+4096 floor(i/16)` in each of 128 repeated blocks. An encrypted user of both halves must supply compatible slot metadata, scale and a carry-domain contract.

| Layout | Max complex CtS error against native trace | Max against ideal lifted projection |
| --- | ---: | ---: |
| B | `3.533994e-8` | `3.534369e-8` |
| C | `3.792276e-8` | `3.792121e-8` |

The pre-existing 19-object producer union remains 7,736,576 B seeded. Twelve new Q2 Galois objects cost 9,440,256 B seeded or 18,874,368 B of expanded coefficients. The total issued native key payload is 17,176,832 B. Existing compatible producer Q2 objects serve both paths where possible. Lower capped objects and fresh Q2 objects with the same Galois identifier are separately issued material. The receipt does not count either key payload or the 16 prepared CtS diagonals as a measured process high-water mark. No keys were issued for an unused suffix. Public transform precision depends on the actual packing and diagonal encoding scales as B273 demonstrated for the earlier wider transform. [B273 public rounding discrimination](273-public-cts-diagonals.md)

The successful phase check supports a substantially smaller logical CtS for this coefficient encoding. It does not execute EvalMod, an inverse RMS, or the final encrypted residual multiplication. A next candidate needs an independently priced carry-domain solution, such as sparse bridge issuance with an exposure review, before a B272-class polynomial can be commissioned on the actual phase. This dense profile's observed carry overrun is already a counterexample to its use with the frozen interval. Concrete security, joint key exposure, uniform decoded precision and wall time remain open.

## Reproduction

The first compile caught a local name shadowing the imaginary accessor and ran no native draws. Compiled source `4e138890b3497524967f195cccfb381465970d32` then ran the one frozen paired block on macOS ARM64 using Go 1.25.2, Lattigo v6.2.0, and cooperative reservation `9ac46b22-9046-4ff1-a378-39a49d41a3ec`. Python 3.12.12 independently replays the q0 principal, exact integer wraps, full native traced phase, and both complex coefficient halves. No performance window was used. [Compile preflight](../../benchmarks/batch-274-sparse-raised-phase-preflight.log) · [Native log](../../benchmarks/batch-274-sparse-raised-phase.log)

```sh
python3.12 -B -m experiments.replay_b274_sparse_raised_phase \
  | diff - benchmarks/batch-274-sparse-raised-phase-replay.json

# Use a clean checkout of the compiled source and a fresh receipt path.
out=$(mktemp -d "$PWD/.check/b274.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
source_rev=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner mollu-b274-sparse-phase --kind verification \
  --cpu 1 --ram-mib 2700 --scratch-mib 180 --wait-seconds 30 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B274_SOURCE="$source_rev" \
  MOLLU_B274_RECEIPT="$out/native.json" MOLLU_B274_FIXTURE="$out/fixture.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v -run '^TestBatch274SparseRaisedPhase$'
```
