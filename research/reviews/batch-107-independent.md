# Batch 107 independent review

Reviewed on 2026-12-03 KST against the specification frozen at
`f587356`. I reconstructed the pinned dyadic gap words and
separately rounded each unary projection. I expanded the cubic
in monomials and summed its endpoint products over each head,
using exact signed integer operations after a conservative
overflow check. The reference calculation used binary64 and
includes the attention mean. This replay used the pinned
checkpoint, macOS arm64, Python 3.12.10, and NumPy 2.3.5.
[Protocol](../batches/107-modular-attention-width.md)

| Gap and unary fraction bits | Peak complete projected error |
| --- | ---: |
| 8, 15 | `0.000646446269` |
| 9, 12 | `0.000808484402` |
| 9, 13 | `0.000462173439` |

I recovered the selected negative numerator extremum
`−205681157655896164` at tokens `(283,445)`, feature 20.
Its fixed denominator is `2^57`. The largest error occurs
at `(432,300)`, feature 20. The selected cubic itself uses 45
signed bits. The complete selected output uses 59 signed bits
and a centered exact CRT decoder needs a product of at least
`411362315311792329`. The 59-bit conclusion concerns the chosen
unreduced integer representation over these token pairs and
address choices. It leaves nonlinear rounding, different
representations and a global precision optimum open. The
selection ranges over the executed overflow-guarded profiles.

## Arithmetic and residue witnesses

The archived widening example ties both addresses to the same
gap and unary values. All four table lanes have identical
residues modulo `2^46` at the torus representation boundary.
For an independent witness take tokens `(5,113)`, head 0,
feature 50, fixed-point gap `59/512`, and quantized unary
difference 1. The nominal address is 3. Addresses −7 and 8
are both permitted and select table rows `[0,32764,0,−2648]`
and `[0,32803,−234,−2335]`. Their output numerator difference
is `250425323`, even when the mean is included. At the chosen
embedding factor 32 the output difference is `8013610336`
modulo `2^46`. Integer polynomial evaluation on the raw phases
preserves the common congruence. It therefore cannot return
both exact targets in that representation. This property
allows a polynomial with any degree and fixed retained inputs.
The same public polynomial must be applied in both cases.
Local approximation, bit extraction and keyed representations
with other information have separate contracts.

I also recomputed a separate nominal-address collision at
feature 20. The numerators `−203865386473607180` at `(415,268)`
and `83864142398010536` at `(199,234)` agree at residue `147691`
modulo `786433`. Their clear outputs are approximately
`−1.414579477525` and `0.581985113113`. A function of only that
one residue and the public coordinate gives the same answer
for both cases and cannot meet the `5e−4` gate. The argument
does not assume a linear decoder. Other encrypted coordinates,
different primes and a changed encoding have separate scope.

## Consequence for the direct proportional bridge

For the archived Batch 106 three-digit sample at draw 0,
`model:273:426:5`, lane 1 has word `44650` and positive phase
error `1657324335104` in torus words. The ideal proportional
rounding condition for a field `p ≡ 1 mod 2^18` imposes
`p < 1484718654619648 / 404620199`. I enumerated positive
`k·2^18+1` below this exact threshold with the repository's
64-bit primality test. Only `786433` is prime. Thus before
additional transport effects the frozen direct rounding
contract cannot provide a sufficient distinct-prime CRT basis
for every archived sample. The opposite residue class gives
other moduli, with three sub-threshold primes whose product
is large enough geometrically. Those primes are `−1 mod 2^18`
and the pinned backend rejects them because their supported
power-of-two cyclotomic order is below 16. This concerns the old
dyadic table, field family and ideal rounding cell. Retabling
in a target field, extended-slot arithmetic and real key
transport have different premises.
[Archived source phases](../../benchmarks/batch-106-raised-cubic-raw.json) ·
[Proportional bridge](../batches/108-torus-residue-bridge.md) ·
[Pinned parameter validation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go#L103-L115)

The archived finite sweep and its witnesses can be replayed
against the pinned checkpoint. This does not run FHE or prove
any security or timing result.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_modular_attention \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-107-modular-attention-width.json
```
