# Batch 282 · Feasible stock scale schedule fails scalar precision

The B281 high basis runs the shortened stock cosine, its
three double angles and the F40 inverse at F = 2²⁰.
The native APIs reach Q5 and Q1 at the exact requested scale.
The fresh path still fails the 5e-4 complex gate. A zero-mask
control with the same encoded plaintext also fails nominally
and diverges during the stock sine schedule. This rules out
the frozen scalar configuration before any encrypted CtS
connection is warranted.
[Frozen protocol](282-fresh-scalar-spec.md) ·
[Complete raw receipt](../../benchmarks/batch-282-fresh-scalar-raw.json) ·
[Numeric and exact key replay](../../benchmarks/batch-282-fresh-scalar-replay.json)

| Worst of the twenty public points | Fresh | Same encoded plaintext, zero mask |
|---|---:|---:|
| Clear frozen inverse evaluated on the decoded input, error to target | 0.06920 | 0.007136 |
| Native sine magnitude | 7.0274e37 | 1.33784 |
| Native sine error against the clear stock computation from that input | 7.0274e37 | 1.97206 |
| Native inverse error to the target | 5.4594e20 | 11,388.63 |

The ideal clear nominal chart yields a maximum final error
of 7.5585e-5 on these points. Encoding the original vector
at 2²⁰ changes the complex coordinate by up to 4.532e-6.
The fresh encryption adds up to 4.928e-5 compared with the
encoded plaintext. The clear diagnostics show that those
input changes already violate the inverse error gate in
both cases. The stock sine output also differs substantially
from clear evaluation on each actual decoded input.
The zero-mask control demonstrates that a large evaluator
error persists without encryption noise. This run measures
the combined cosine and double-angle stage and leaves the
first internal operation causing its discrepancy unresolved.

All observed native coordinates were finite, including those
far outside the fitting interval. An optional clear F40
diagnostic applied to the out-of-domain fresh sine produced
values beyond binary64 for all twenty points. The archived
big.Float hexadecimal report and the independent exact
leading-term bound keep that overflow distinct from the
native scalar result. The control has no fresh mask and
does not establish a security or minimum-noise claim.

Only one Q13/P0 seeded singleton relinearization key was
issued in each attempted execution. The complete receipt
records its actual 27,527,296 serialized bytes and
55,050,240 expanded coefficient bytes. No Q14 key,
rotations, ring transfer, CtS, producer lineage or timing
were executed. The B281 producer's sampled correctness
and the B277 ideal truncation bound retain their stated
scopes.

## Reproduction and attempt accounting

The initial source `ee8786f` logged a numerical failure
with a fresh final error of roughly 4.76e20. Its JSON
writer subsequently failed when a diagnostic exceeded
binary64 and did not produce an accepted raw bundle.
The correction in `f3581829ae7e1b1ae35c8f8b6e2fbe1c3dbebbea`
changes only serialization of oversized diagnostic values.
One integrity retry with fresh entropy then recorded the
complete rejection and the predeclared zero-mask control.
There were no parameter or accuracy adjustments.
[Initial incomplete attempt](../../benchmarks/batch-282-first-receipt-failure.log) ·
[Complete attempt log](../../benchmarks/batch-282-fresh-scalar.log)

The two runs used distinct cooperative CPU1 leases
`a5e7e628-349d-4d19-a841-04d7095751f0` and
`12618db0-2914-425a-8a32-d54376c8359e`, Go 1.25.2,
Lattigo v6.2.0 and macOS arm64. The recorded arithmetic
and serialized sizes reproduced using Python 3.12.12.

```sh
python3.12 -B -m experiments.replay_b282_fresh_scalar \
  | diff - benchmarks/batch-282-fresh-scalar-replay.json

out=$(mktemp -d "${TMPDIR:-/tmp}/mollu-b282.XXXXXXXX")
python3.12 tools/research_resources.py run --owner mollu-b282 --kind verification \
  --cpu 1 --ram-mib 2600 --scratch-mib 96 --wait-seconds 20 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B282_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B282_RECEIPT="$out/native.json" go -C experiments/quantized test \
  -mod=readonly -p=1 -count=1 -v -run '^TestBatch282FreshScalar$'
```

If continuing this branch, isolate the first deterministic
loss using a transparent scalar trace of the Chebyshev
output and each double angle before buying a large key bank.
A separately modeled F = 2²¹ and inverse output 2³² can
meet the scale guards on this basis. Its coefficient
rounding and precision remain untested.
