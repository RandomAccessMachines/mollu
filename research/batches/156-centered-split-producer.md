# Batch 156 · Centered split dot on one F30 field

Frozen encrypted test on 2026-12-03 KST at `535b7c973c7020fa756d3f4fee2dd8b52d602993`
after the independent finite B14/B15 prescreen and before native
implementation. Let `B=2^14`, write each F20 projected coordinate
`x=B*xH+xL` with `−B/2 ≤ xL < B/2`, and keep the B154
separate Q, K₀ and K₁. Use the exact integer gap approximation
`W' = B Σ(qH*(k0−k1)+qL*(k0H−k1H))`. Its omitted term is
`Σ qL*(k0L−k1L)`. Keep both mixed terms. The signed F26 integer
is `W'/B`, stored in the existing F30 plaintext field independently
of the final F30 output encoding.

The exploratory finite scan checks B15 first and B14 second, on all
512×512×64 outputs. It selects B14 for native evaluation because
both fit and B14 has the stronger measured finite accuracy margin.
Retain the same B152 values, table, rounding and error gate. Freeze
the native candidate at B14. It uses issuer-split coordinates of the
same separately projected Q and K. Deriving those digits from a
ciphertext containing one unsplit scalar per term requires a
separate conversion.

Place 32 queries and four heads inside each 8,192-slot BGV row in
the order `q+32h+128r`. Repeat a sixteen-term block with eight dot
coordinates for each of the two products. One ciphertext each stores
`[qH,qL]`, `[k0,k0H]`, and `[k1,k1H]`. Subtract the key operands
and use one relinearized SIMD product, one native rescale, and four
sequential rotations 128, 256, 512 and 1,024. It releases one
replicated gap ciphertext with canonical centered representatives.
Require an exact oracle for all physical slots after the fold and
level Q1, scale one, degree one and unchanged BGV batching metadata.

The strong native arithmetic control evaluates the exact F40 dot
in the smallest centered splitting field 40,311,838,474,241 for
the B154 finite interval. It uses one encrypted product and three
rotations from three encryptions, with the same Q/P and levels.
Reuse compatible realized Galois and relinearization keys within
each draw. Charge only each arm's serialized active bank as modeled
deployment material. No memory-residency comparison uses a shared
test process. If the wide control fails, preserve the first failed
stage and use a two-field baseline only as a separately declared
intervention. Use four draws, balanced AB/BA/AB/BA, and a disjoint
warmup. Timing remains diagnostic process CPU. Keep input preparation,
key generation, serialization and trusted decryption outside it.
Start on the same row layout at N=1024 and two queries.

This stage stops at a ciphertext holding the gap. The encrypted
nonlinear address, the coefficient image of the gain, value layout
and subsequent model layer are outside this clock. The width
change is scoped to the gap producer.

### Frozen Lean target

`Mollu.ProjectionIngress.split_difference_residual` takes
arbitrary integer bases and coordinate digits and proves that the
exact query times the difference of reconstructed keys minus the
retained product equals `qL*(k0L−k1L)`. No sign assumption is needed
for the identity. The finite oracle checks the centered digit
conditions and computes the observed error separately.
[Integer decomposition and digit removal](https://eprint.iacr.org/2022/1363) ·
[Prior exact raw-scalar bound](146-raw-selector-depth.md) ·
[Source projections](154-encrypted-projection-control.md)

## Outcome

B14 passes all 16,777,216 model features, with maximum outward
error `0.000452522` and raw F26 range `[-1214713699,1230224758]`.
It changes 754 bins and 64,776 rounded coordinates. B15 also
fits and passes at `0.0004953604`, leaving a smaller accuracy
margin. The exact B14 raw-gain polynomial still requires depth
at least 29 over the complete observed-width interval. The scan
finds 424,918,391 constant-tail points and a distinct gain at zero.

At N=1024 both arms pass the first fixture. At N=16384 both
arms match the full 16,384-slot oracle at Q1 on all four packets
and all four disjoint warmups. Split and exact-wide medians are
15.347 and 12.7505 ms diagnostic CPU. Their paired median CPU
ratio is 1.198280, with a larger split cost in every block.
Both send 2,360,346 B of inputs and a 524,622 B gap. The extra
Q1 rotation increases the active serialized split bank from
7,865,374 to 9,438,470 B. These sizes are the serialized payloads
from a common test process. Memory residency remains unmeasured.
[Finite grid](../../benchmarks/batch-156-centered-split-grid.json) ·
[Small raw](../../benchmarks/batch-156-centered-split-small-raw.json) ·
[Full raw](../../benchmarks/batch-156-centered-split-diagnostic-raw.json)
