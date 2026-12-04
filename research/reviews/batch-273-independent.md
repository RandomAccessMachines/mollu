# Independent replay of the public diagonal attribution

I inspected the secondary Go diagnostic separately from its
author and rebuilt and reran the full public-only comparison
from integrated source `5dbcdfd0ff72f88e3d756ee4d794b8e0ddcd7a03`
on Darwin ARM64 with Go 1.25.2 under lease
`ca544d23-df3e-4c78-ad1f-081356278fb9`. The command in the
batch report passed. It used the same B268 archived lift and a
different executable from the original public replay. The
parsed `profiles` records matched exactly in this local rerun.
The new receipt SHA-256 is
`bacc79b76885a9e1bd3af70a3688707ada60b94f4232a2ced57541fc677f29ff`.
[Reproduction command](../batches/273-public-cts-diagonals.md#reproduction) ·
[Original data](../../benchmarks/batch-273-public-cts-raw.json)

Both the unrounded and rounded paths use the same lifted
coefficients and stock DFT factors. The encoded path presents
the realized diagonal values after undoing their BSGS
pre-rotation and obeys the actual rescale factor grouping.
The near-exact full-output agreement against the original
native readouts, together with the unrounded control, isolates
public diagonal rounding as the dominant observed change.
The same conclusion cannot be drawn from one aggregate error
line alone. The meaning of the modeled repair errors is ideal
continuation from the rounded public outputs. They reject those
particular public factors for this gate. They do not measure an
encrypted alternative, memory residency, runtime, or a uniform
error bound. [Source](../../experiments/quantized/stories_b273_public_cts_test.go)

A separate source pass verified the `−giant` pre-rotation,
single Montgomery conversion reversal, `+giant` slot restoration,
and trusted bit reversal on the even-indexed coefficient order.
At the upper level each single diagonal allocates 3,145,728
coefficient bytes. Multiplying that by the realized 78 or
191 factor operands reproduces the reported top-group totals.
