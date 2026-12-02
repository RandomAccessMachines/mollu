# Batch 026 the one-bit projection works with separate ciphertexts

For 512 independent signed eight-feature projections, both
the CKKS control and the separate BGV/BFV control produced the
declared rounded output on the frozen Q/P chain. The packed
BGV/BFV candidate failed before the final row exchange. No sampled
packed configuration met the output gate. [Frozen contract](../batches/026-parity-projection.md)

| Accepted control | Input Q levels | Output Q level | Column rotations | Ciphertext products | Rescales | Serialized keys |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| CKKS with encrypted parity | 2, 3 | 2 | 6 | 3 | 1 | 8,390,446 B |
| Separate BGV with BFV tensoring | 3, 3 | 3 | 6 | 3 | 0 | 10,487,950 B |

The CKKS control uses a noncanonical scale near `2^106` at
the release boundary. All 4096 output lanes met the complex
`0.25` gate and therefore round to the requested integers.
The largest error over three fresh runs was below `0.02449`.
The separate exact-integer control checked all 8192 physical
lanes. Its mask and weight plaintext products were charged.
Its key footprint is about 25% larger. The row exchange is
absent from both accepted controls. These are operation
counts, serialized bytes, and correctness results. Latency
and uniform noise guarantees remain open. [Encrypted replay](../../benchmarks/batch-026-parity-macos-arm64.jsonl)

The standard BGV schedules with one or two early rescales
lost exactness during the parity reduction. The packed BFV
variant passed its first two reductions and lost exactness
in the third. An exhaustive public search minimized the
centered coefficient ℓ1 proxy for its two row masks, with
no recovery of correctness. Inspection of Lattigo v6.2.0
then established that stock encoding copies **canonical**
plaintext coefficients into Q before applying the inverse
plaintext modulus. The optimization reduced a proxy whose
representatives differ from the real mask lift. The evidence
does not isolate the cause of the decoding failures. These
gates concern the frozen chain, `T=114689`, and tested layouts.
[Failure diagnostics](../../benchmarks/batch-026-bgv-diagnostics-macos-arm64.txt) ·
[Lattigo encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

Lean verifies the addition and public-weight laws for the
signed parity and the quotient identity over integers and
fields where four is a unit. The exact oracle also confirms
that one initial parity tag leaves a degree-127 barrier for
two consecutive floors. On the fixed projection, equal even
inputs in its −3 and +4 coordinates realize every even byte
dot with constant original tags. A fourth-root tag carries
the next bit in exact arithmetic. It passed a 256-byte sweep
and 6,400 weighted boundary cases in the field oracle.
Independent review reproduced the finite difference and
checked the CKKS ideal signal bound. [Lean proofs](../../Mollu/ParityProjection.lean) ·
[Exact cases](../../benchmarks/batch-026-parity-exact.json)

Change only the row-mask lift next. Construct the actual Q
operands from centered plaintext coefficients, compare stock
and signed lifts under identical masks and scales, and test
every encrypted stage. This isolates the observed proxy
mismatch. Keep the reduced plaintext modulus and any changes
to the ciphertext basis for separate experiments.

```sh
python3 -m experiments.parity_projection | diff - benchmarks/batch-026-parity-exact.json
(cd experiments/ckks && GOMAXPROCS=2 go test -json -p=2 -count=3 -run '^TestBatch026')
# The opt-in diagnostics exercise recorded failure modes.
(cd experiments/ckks && MOLLU_BGV_PARITY_DIAGNOSTICS=1 GOMAXPROCS=2 go test -p=2 -count=1 -v \
  -run '^TestBatch026BGVParityProjection$')
```
