# Batch 071 ordinary output from inherited striped FFN

Frozen on 2026-12-03 KST at source base
`a10add3f5b217256def28cb28dea48dd3d994d9b` before running the numerical
screen. Start from the [Batch 070 input and gate schedule](070-inherited-striped-ffn.md).
Preserve the pretrained Stories260K weights, complex step, degree-eight
gate, N=16,384, all 8,192 physical slots, and the ordered Q and P from
the [Batch 069 receipt](../../benchmarks/batch-069-single-query-qualification.json).
The output is one ciphertext carrying the usual period-64 vector, at
level zero with scale `Δ = 2^34`.

Use the positive rotation convention `R_d(Y)[s] = Y[(s+d) mod 8192]`.
The W2 down map `D` puts its 64 partial outputs for hidden group `g` at
`32k+2048g` for `0≤k<64` and `0≤g<4`. At its ideal output all other
slots are zero. The direct scatter has diagonal `31k` with a public
indicator at `k+2048g` for each `k`. After scatter and the single shared
rescale, apply rotate-and-add at shifts `2048, 4096` to sum groups and
at shifts `-64, -128, -256, -512, -1024` to fill the ordinary period.
Late complex-step extraction uses `imag(z)/(1/64)`.

Test a factored scatter using the rotated-support identity. Since
`32a + 2048g - 31k ≡ k (mod 32)`, `R_(31k)(Y)` is supported on
that residue class for ideal `Y`. For `k<32`, replace the direct
selector by the indicator `L` of the first 32 slots of each
2048-slot block. For `k≥32`, replace it by the indicator `H` of
slots 32–63. The factored output before final folds is
`L·U + H·R_992(U)` where
`U = (I+R_496)(I+R_248)(I+R_124)(I+R_62)(I+R_31)Y`.
This takes two public masks and six rotations. Errors at non-anchor
slots of the computed D output can propagate through the wider masks
and the rotation sums. Test that effect directly on approximate D.
Compare to the direct scatter with the same concatenated scale.
[Prior packed matrix reductions](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7) · [Prior CKKS layout conversions](https://people.csail.mit.edu/devadas/pubs/pldi24_fhelipe.pdf)

## Frozen precision screen

Read the public B054 encrypted-input fixture used by B069, identified
by SHA-256 `54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451`.
Rebuild its ordinary clear inputs, complete B070 sliding gate windows,
and complex-step activation. Independently form the unstriped FFN
reference from the two dense affine products and the W2 product.
Require the ideal schedules to match the independent reference with
maximum absolute complex error below `1e-12` at all physical slots.

Use a binary64 canonical CKKS embedding with odd roots in slot order
`ζ^(5^s)`, integer coefficient rounding to nearest with ties away
from zero and the inverse slot transform. Quantize each public D and
scatter operand at its own scale. The total scale budget is
`Λ = Δ·q[1] / hScale` from the blocked degree-eight geometry. For
both direct and factored scatter screen `log2(scatterScale)` at all
integers 10 through 22, with `DScale = Λ/scatterScale`. Include the
ordinary single-map-scale D with an ideal scatter as a control for
the operand-quantization contribution. The model simulates public
linear operand quantization and its propagation on clear slots.
Encryption, key-switching, rescale noise and rounding in the earlier
activation remain outside the model. It supplies a sampled estimate
of one error contribution under the unmodified backend accuracy gate.

Use rows 0–15 for selection. Independently choose the split for each
schedule with the lowest maximum all-slot output error, breaking an
exact tie by smaller `log2(scatterScale)`. Evaluate only the chosen
split and the control on held-out rows 256–271. Record per-row
maximum absolute error and RMS, largest D off-anchor leakage after
complex-step extraction, and relative error against the fixture's
original-model references. Use the existing `5e-4` complex absolute
ceiling, 5% aggregate relative original-model ceiling, and 15%
per-row ceiling. Any non-finite value fails. Prefer the factored
schedule if it qualifies on both cohorts. Preserve a passing direct
schedule as a control. A failed cohort ends this scale roster. This
experiment produces no server timing or encrypted acceptance result.

Run the reference with the pinned numerical environment and all
numerical libraries restricted to one thread.

~~~sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_ffn_striped_return_screen \
  --fixture .check/b054/encrypted-fixture.json \
  --output benchmarks/batch-071-striped-return-screen.json
~~~

## Outcome

The ideal direct and factored maps agreed with the independent dense FFN
to `2.67e-15` or better across both cohorts. They also matched an exact
integer witness with a distinct value at every source anchor. Both
sampled precision screens failed. Each selected scatter scale `2^15`,
leaving roughly `2^17.464554` for W2.

| Public operand schedule | Calibration maximum | Held-out maximum |
|---|---:|---:|
| 64 direct masks | 0.0125394 | 0.00731577 |
| Two wider masks | 0.0292122 | 0.0194040 |
| Full-scale W2 and ideal scatter | 3.79e-7 | 1.89e-7 |

The selected split introduced `0.01059` calibration and `0.00601`
held-out off-anchor W2 leakage after scaled imaginary extraction. The
wide-mask schedule exposed more such leakage than the direct schedule.
Keep the unmodified `5e-4` gate. Both tails stopped at the sampled public
operand screen before encrypted qualification.
[Oracle](../../experiments/stories_ffn_striped_return_screen.py) · [Raw observations](../../benchmarks/batch-071-striped-return-screen.json)

A linear post-rescale rotate/add tail on the original even-stride
output cannot achieve the intended layout for every striped input.
Such a tail commutes with `R_(-32)`. Shifting a unit at anchor zero by
that rotation gives the next feature at anchor 32, whose ordinary
output must move by one slot. Rotating the original ordinary output
by `R_(-32)` instead puts that feature at residue 32 modulo 64.
The [odd-stride follow-up](072-odd-stride-ordinary-output.md) changes
where W2 deposits each partial and retains the full W2 operand scale.
