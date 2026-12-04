# Batch 285 · The wider native powers pass their diagnosis and the cosine fails

The selected B284 profile preserves the public CoeffsToSlots
operand and avoids B282's loss of resolution in the Chebyshev
powers. Its native cosine still introduces 0.0102134 worst
local error before the double angles. The final zero-mask
inverse error is 88.2740 at the unchanged 5e-4 gate. Close the
selected strict stock profile before issuing a high CtS bank.
[Frozen experiment](285-scalar-trace-spec.md) ·
[Raw native receipt](../../benchmarks/batch-285-scalar-trace-raw.json) ·
[Independent review](../reviews/batch-285-independent.md)

| Maximum over the frozen chart points | B282 control | B284 selected |
| --- | ---: | ---: |
| Nominal input encoding error | 4.53190e-6 | 4.20565e-7 |
| T8 local error | 1.14918e-2 | 1.08473e-7 |
| T16 local error | 9.90872e-1 | 6.64873e-9 |
| Cosine local error | 2.33292e-1 | 1.02134e-2 |
| Double-angle local error, stages 1, 2, 3 | 4.075e-6, 3.795e-6, 5.093e-6 | 1.036e-5, 3.224e-6, 1.989e-7 |
| Final error against the RMS target | 11,388.63 | 88.2740 |

Each local error starts from that stage's actual decoded
predecessor. The cosine uses the actual post-offset input for
its reference, so its local discrepancy includes all baby
and giant scheduling effects between that input and the Q8
result. The separate power trace follows T2 through T16 and
does not isolate T3, T6, scalar multiplications, each baby
step or individual giant joins. Its final EvalMod ciphertext
is bit-identical to the stock Lattigo output in both arms.
The recorded zero-mask invariant excludes input encryption
noise in these traces. Neither arm changes the fitted
polynomial or nominal fixture.

The stock public encoder creates sixteen diagonals in both
profiles. All 1,024 observed nonzero centered Q0 coefficients
remain present. The greatest signed coefficient difference
between matching stored diagonals is one. After undoing
Montgomery encoding and the BSGS ordering, the maximum
scale-normalized slot reconstruction residuals are 5.8652
and 6.0718 respectively, against a scaled maximum magnitude
of about 59.65 million. This checks the public proposal and
leaves the actual encrypted CtS multiplication open.

Each arm issues and reloads one Q13/P0 14-row singleton
relinearization key. The actual seeded size is 27,527,296 B
and expanded coefficient payload 55,050,240 B in each arm.
The selected ciphertext fails while transparent, so no fresh
input is encrypted for it. No encrypted chart lineage,
normalization join, measured runtime comparison or new
security claim follows.

The successful diagnostic ran from `f125330133d475321dc09d03d171676dd379b4db`
under Go 1.25.2 and Lattigo v6.2.0, macOS ARM64, with a
cooperative CPU1 verification lease
`8543ebd6-c35d-46ac-8c49-c2c9d4163cc9`. An earlier build at
`8f87e6b` used the wrong public matrix wrapper type and never
executed. The correction changes imports and the type used
for reading the stored diagonals. It preserves the protocol.
[Execution log](../../benchmarks/batch-285-scalar-trace.log)

```sh
python3.12 -B -m experiments.replay_b285_scalar_trace

out=$(mktemp -d "${TMPDIR:-/tmp}/mollu-b285.XXXXXXXX")
python3.12 -B tools/research_resources.py run --owner mollu-b285-scalar \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 120 --wait-seconds 60 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B285_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B285_RECEIPT="$out/raw.json" go -C experiments/quantized test \
  -mod=readonly -p=1 -count=1 -v -run '^TestBatch285ScalarTrace$'
```

Next, replay the exact stock scalar multiplier quantization
in the cosine schedule against the observed complex values.
If it explains the Q8 discrepancy, measure the room for
joint rounding on that existing coefficient lattice before
changing the chain or issuing new keys. B284's width argument
already closes F = 2²⁵ under the same public gain, output
scale and stock schedule.
