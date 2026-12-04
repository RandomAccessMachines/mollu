# Batch 281 · Wider energy producer restores the chart

Both native layouts pass the original B271 residual, coefficient
chart and strict ScaleDown gates on two fresh key draws under
the wider producer scale. The independently priced N16384
public CtS matrix also encodes nonzero at F = 2²⁰. This
qualifies the sampled producer and removes the previous
all-zero public matrix obstruction. The encrypted CtS
boundary and functional continuation have not been tested.
[Frozen protocol](281-wide-energy-spec.md) ·
[Native producer receipt](../../benchmarks/batch-281-wide-energy-raw.json) ·
[Exact phase and geometry replay](../../benchmarks/batch-281-wide-energy-replay.json) ·
[Public encoder log](../../benchmarks/batch-281-public-cts.log)

| Worst across the two independent draws | B | C |
|---|---:|---:|
| Retained residual complex model error | 3.0741e-4 | 3.1534e-4 |
| Q0 chart prepared error | 1.5101e-5 | 1.8445e-5 |
| Q0 chart model error | 1.9228e-4 | 1.9395e-4 |
| Q0 chart off-support error | 4.4374e-6 | 2.2522e-6 |
| Strict principal magnitude divided by q₀ | 0.08579314 | 0.08579225 |

The measured computation preserves the Q1 residual reply
scale 2⁵¹ and the B271 in-place feature fold. The paid
q₂ rescale now yields a common square scale of about
1.51849e9 and a final chart scale of 9.39513e8. The strict
copy keeps all coefficients, retags to 2³⁰ and validates
the native multiplier two to 2³¹ at Q0. The independent
integer replay checks the centered signed int64 arrays,
the ideal sum of 64 automorphisms and the final identity
on the observed phases. The native word audit checks all
16,384 NTT coordinates per strict copy. A realized word
error at the fold may be similar in count to B279 while
representing a much smaller error at this chart scale.
The comparison changes both q₀ and the paid multiplier,
and uses independent key draws.

The serialized packets are 2,361,698 B each. Both realized
shared key unions have four Q2, ten Q1 and five Q0
objects, costing 7,736,576 B native seeded and 15,466,496 B
expanded coefficient storage. A hypothetical coefficient
bit packing with native headers would cost 1,560,930 B per
packet. The stock serializer retains 64-bit words. These
are packet and key object sizes, with no process-memory
or latency measurements.

## High-basis price and public encoding

The separate N16384 shape uses q₀ = 17179672577 and
a CtS-only top prime 562949952798721, with the twelve
unchanged B278 scalar limbs and the original q₁/P₀.
Its exact QP product has log₂ about 428.163772. The next
nominal pair with the same 15-bit gap and maximal splitting
primes is 430.163775 bits and exceeds the adopted screen.
These size checks alone establish no cryptographic security.

The stock one-factor sparse CtS encoding at F = 2²⁰ has
sixteen public diagonals and largest unencoded slot
magnitude about 1.05965e-7. All 3,932,160 Q and 262,144 P words
are nonzero. The test reruns B278's zero-at-low-scale control
and its high-scale nonzero control. It encodes public data
only and generates no high evaluation keys. Availability of
meaningful public operands leaves actual CtS arithmetic,
sparse carry transport and downstream precision to check.

The ideal coefficient amplitude for this chart is
0.109374953858, with an exact ratio about 0.999999578
to B272. Standalone lattice scalar evaluation can therefore
reuse the B277 truncated cosine and F40 polynomial on
this priced geometry as a next precision gate. Keep that
result separate from encryption of the producer's chart,
which would additionally require the actual low-to-high
transition and its key and error accounting.

## Reproduction

The native producer source was
`43fea895bcbf6e05821569f9b5f10a28c9f40631`; the public
encoder source is `22264e8`. Both ran locally with Lattigo
v6.2.0, Go 1.25.2 and macOS arm64 in separate CPU1 leases.
The raw outputs carry the actual source and binary identity
where available. The exact Python 3.12.12 replay also
reproduced B279's prior rejection byte for byte after
sharing the arithmetic checker.
[Producer command and log](../../benchmarks/batch-281-wide-energy.log)

```sh
python3.12 -B -m experiments.replay_b281_wide_energy \
  | diff - benchmarks/batch-281-wide-energy-replay.json

out=$(mktemp -d "${TMPDIR:-/tmp}/mollu-b281.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
python3.12 tools/research_resources.py run --owner mollu-b281 --kind verification \
  --cpu 1 --ram-mib 2600 --scratch-mib 160 --wait-seconds 20 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B281_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B281_FIXTURE="$out/fixture.json" MOLLU_B281_RECEIPT="$out/native.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v \
  -run '^TestBatch281WideEnergy$'
```
