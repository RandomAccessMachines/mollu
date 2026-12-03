# Batch 233 · Native same-bank block-binary donor rotor

Freeze 2026-12-04 KST from `e48651d`. Reuse the exact B223
encrypted Q/K ingress for query `(259,421)`, head zero, with the
archived B220 public chart and field 193. Use a generated Go test
overlay that changes only the rotate call in the pinned B223 donor.
Keep that source file byte-identical on disk. The probe calls the
unchanged sequential rotor and the native B230 source-major block
rotor with identical rounded body, public masks, and realized qPR
row pointers. Check the realized source bits obey the consecutive
one-hot block contract before either rotor. [B223 source contract](223-protected-remainder-spec.md) ·
[B230 exact arithmetic](230-block-selector-fusion.md)

Fix physical degree 512, 32 strands, `q=87961108481`,
`P=4503599627763713`, `R=2305843009211662337`, and the same signed
H32 accumulator key. Preserve the negative mask monomial, do
not reissue any intermediate, and skip public zero mask words in
both arms. The fused schedule performs one hoisted centered qP lift
per entering strand in each nonempty block, scatters and sums raw
qPR products, and does one centered lowering per output component.
Check the exact B230 small reference and the native full-ring arm
outputs against the declared signed P-monomial. Require bit-identical
key material and public words across the arms. Do not require
ciphertext or realized error equality between algorithms.

On the one actual F40 draw record each full qP carrier residual and
its peak, the paired error difference, the observed transformed and
key counts, raw buffer geometry, and closed or open precision gates.
For the selected readout verify the weighted sum of carrier residuals
with exact integers against `tφ(G)_0−P J_0 mod qP`. Preserve the original
address guard, carrier peak `< floor(P/2)` and selected chart
`6|η|≤P`. A guard failure stops that path and remains the only native
observation. Record both arms where they reach the declared checks.
The B228 carry, same-value product and vector release remain outside
this donor intervention. [B228 downstream gate](228-fused-constant-projection.md)

Build with the local ordinary CPU allocator, Go 1.25.2, two workers,
`GOGC=100` and `GOMEMLIMIT=2500MiB`. Execute one fresh key/input block
in fixed sequential then fused order for correctness. Record compiled
source, unmodified and overlaid donor hashes, fixture fingerprints,
binary, and sampler assumptions. No warmup series, replicate draw,
timing ranking, or exclusive CPU window. Preserve any failed launch
and change only independently identified harness faults. A passing
observed pair qualifies a future B228 downstream differential.
