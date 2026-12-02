# Batch 055 independent arithmetic and wire review

Using the captured FP32 input and weight words, I independently
rounded the three maps to the frozen integer scales and evaluated
the output-51 witness directly with Python integers. In both cases the
maximum witness is at combined row 3. The frozen-center width is
`28556968935361721866319217387431529235` for integer powers and
`27872944611470220518644996847955385` for central factorials.
The bit lengths are 125 and 115. The exact local widths concern
the fixed chosen encoding and center.
[Model and width evidence](../../benchmarks/batch-055-stories-ffn-exact-width.json)

The reduction does not change the three-lane count at the
measured `q0=140737488486401` for either checked ring. The
separately rescaled native endpoint estimate at degree 8192
is `3×8192×2×8×(5+1)=2359296` bytes before headers. It exceeds
the actual 2,097,884 bytes of the new CKKS control. This counts
four dropped input limbs for a degree-one output and one
packed ciphertext per residue. Different RNS schedules,
batched transports and active bases can change the comparison.
[Real control receipt](../../benchmarks/batch-054-stories-ffn-degree-eight-m1max.json)

I recomputed the modular leading coefficient on input ray
`x e0` for each recorded prime. With slope vectors `a,b`
from the gate and up maps, and final normalized weights w,
the leading output term is proportional to `∑w a⁸ b`.
The order-eight alias changes that to `∑w b⁹/9` for
the integral's leading term. I recovered the exact nonzero
coefficients and aliases in both basis families. The Lean
witness `X∏(X-a)` also separates the derivative from
any set of fewer than nine nonzero samples at degree nine,
without relying on the special roots or this model.
[Frozen arithmetic](../batches/055-tangent-arithmetic.md)

The widened BGV receipt gives three exact key draws. Both
paths use four products, four rescale calls and level-one
outputs. Their input and output sizes are exactly equal.
The field arm increases the serialized bank by 394,144
bytes in exchange for one rather than two input affine maps
and four extra directions-reduction rotations. The shorter
five-Q receipt places each first mismatch at the down map.
The final coefficient residual is a centered modular
diagnostic. Its change and the wider pass are evidence about
the tested headroom, with no unique attribution for every
noise term.
[Passing six-Q receipt](../../benchmarks/batch-055-field-jet-bgv.json) ·
[Failing short-Q receipt](../../benchmarks/batch-055-field-jet-short-q-failure.txt)

The full-width 16-direction count is an occupancy bound for
literal simultaneously packed evaluation. Sender tiling
would exceed the measured wire before arithmetic. The same
number alone gives no conclusion about wire after a server
repack. Pairwise square-zero evaluation has a different
plaintext capacity, codec and error law. The recorded
constructor rejection and conditional phase theorem leave
that backend comparison open.
