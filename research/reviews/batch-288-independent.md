# Batch 288 · Independent even-giant review

The frozen algebraic and arithmetic replay passes. A separate
Chebyshev coefficient reconstruction verified both identities
`P=A+T_m B`. At `m=12` the branch degrees are 10 and 16. The
`j=28` product introduces a `T4` alias, which A cancels.
The ordinary degree-16 branch finishes at Q8. Separating its
T16 term keeps the remainder at Q9, but the three tested T12
schedules still exceed the strict scalar-add scale limit by
approximately 24.2711, 18.6648 and 19.6123 bits.
[Frozen protocol](../batches/288-even-giant-spec.md)
· [Exact receipt](../../benchmarks/batch-288-even-giant.json)

For `m=14` the branch degrees are 12 and 14. The even T6
product consumes q11 and carries its T2 correction. The
even T14 product then consumes q10, also with a T2
correction. The two four-baby branches have caps Q12, Q11,
Q11 and Q10. Both finish at Q9; the B branch target scale is
`M/S14`, so multiplying by T14 produces scale `M` for the
last join. The graph uses 12 ciphertext products, ten
relinearizations and 14 rescale calls. It requires a single
Q13 relinearization key. These are modeled operations and
material requirements.

I independently evaluated the archived sine coefficient
array using the degree-64 canonical embeddings. Its exact
coefficient antisymmetry makes the slots real. At
`I=e=0`, the sine is approximately `−0.744793486`, and the
ideal F40 output is `10.367935671` against a target of `8/3`.
The error `7.701269004` agrees with the directed receipt.
The maximum absolute sine is about `0.755858301`, beyond
the `41/64` real guard. These results reject the only
structurally admitted row in the public ideal-suffix test.

The replay covers the frozen polynomial, input chart,
basis and five specified outer-power schedules. Other
factorizations and a different suffix remain open. No
encrypted execution or timing was performed for this review.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b288_even_giant.py --verify
```
