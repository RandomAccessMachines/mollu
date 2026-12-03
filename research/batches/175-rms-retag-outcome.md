# Batch 175 · Retag succeeds and the narrow two-angle fit fails

Changing the Q0 scale tag to `2^28` preserved both ciphertext
coefficient arrays. All decoded coordinates equaled the previous
decoded values multiplied by 64 in the tested encryption. The
period and amplitude correction identities replay over exact
rationals. The two fixed public packets' conditional principal
radii, before bridge error and assuming the existing incoming
all-slot error gate, were 0.0022690 and 0.00187393. Both fit
the configured radius 1/256. This is a result for the frozen
packing and values. [Frozen screen](175-retag-rms-screen.md)

The ideal inverse-free sine's analytical estimates on the same
coefficient profiles were at most 0.000206 under the same
incoming allowance. The actual exported CosDiscrete polynomial
with two double angles failed the predeclared screen. Its
maximum per-coefficient endpoint errors reached about
`5.47e-5`. The summed slot-error estimates reached 3.483
against a `5e-4` screen. Replaying the actual dyadic polynomial
and double-angle constants over the rationals gives
`5.307465849e-5` for carry −17 and zero underlying fraction.
The latter shows an approximation error even at the center
of that carry interval. The summed diagnostic does not
establish the error of a realizable encrypted packet.
[Raw coefficients and finite screen](../../benchmarks/batch-175-rms-retag-screen.json) ·
[Exact replay](../../benchmarks/batch-175-rms-retag-replay.json)

There is a useful tighter carry calculation for future
specifications. With sparse weight 32 and `H=(q0-1)/2`,
the pinned body midpoint convention permits magnitude
`H+1`, while each mask and centered remainder is bounded by
`H`. The negacyclic convolution and the centered lift give
`|z-r|≤34H+1=17q0-16`. Since `z-r` is an integer multiple
of q0, the pre-return carry is at most 16 in magnitude.
This scope ends before the high sparse-to-dense rounding
and any normalized CtS perturbation. The frozen screen
included −17 through 17, and it retains that failure.
At −16 the exact zero-fraction residual has magnitude
`1.218e-7`, so a revised fit would still need a checked
cost and phase envelope.

The projected additional coefficient bank is 3,934,257,152 B
at N=16,384 and 8,837,398,528 B at N=32,768 with its full
slots. Those are provisioned representations for the
projected arms. They omit the earlier projection/RMS work
and MLP keys. The exact working QP has log2 about 867.36.
The lookup fit did not authorize a memory-heavy encrypted
refresh. The only encryption in this screen checks the
retag itself. There is no new refresh accuracy, performance
or security claim. Treat the exact carry theorem and a
better discrete fit as prerequisite evidence before another
full-size refresh attempt.

## Reproduction

Run from the repository root with the pinned Go 1.25.2
and Lattigo v6.2.0. The screen ran on macOS ARM64 with
`GOMAXPROCS=2` under a 4 GiB cooperative lease.

```sh
python3 -B -m experiments.replay_rms_retag_screen \
  | diff - benchmarks/batch-175-rms-retag-replay.json
lab="$PWD"
out="$(mktemp -d "$lab/.check/b175-repeat.XXXXXXXX")"
cd "$lab/experiments/quantized"
python3 "$lab/tools/research_resources.py" run --owner b175-screen \
  --kind experiment --cpu 2 --ram-mib 4096 --wait-seconds 90 -- \
  env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B175_FIXTURE="$lab/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B175_RECEIPT="$out/screen.json" \
  go test -p=2 -run '^TestBatch175RMSRetagScreen$' -v -count=1
```
