# Batch 128 · Finer bundled lookup through the eight-head fold

Frozen 2026-12-03 KST from `c4354b9` before new encrypted
sampling. Test whether the `9×5` blind-rotation profile that
improved B124 terminal margin can satisfy the full B127
four-feature residue gate. Compare it with the separate
`11×3` profile, not the rejected `11×3` bundle. The pair
`(113,257)`, stride four, degree-8192 target, Q, P, scale,
features `0,20,37,52`, mixed gap/value RGSWs and encrypted
means are identical to the B127 operation contract.

Each of two independently sampled key blocks uses one
degree-2048 secret and one independent target secret. Issue
two blind-rotation banks under the same source secret, share
one realized target switch, all eight original encrypted gap
inputs, all 32 realized field/value gadgets and both encrypted
means within each pair. The three- and five-digit arms use
their own correct bank. Each deployment needs only its own
bank and the common switch, from their actual serialized sizes.

Warm up with `(490,505)`. Use `(259,421)`, `(423,111)`,
`(416,457)`, `(346,62)` in that order in each block. Two token
pairs contain the original witnesses and two are new to this
fold. Draw fresh ciphertexts for every packet. For zero-based
block and measured position start with arm `(block+position)%2`,
where zero is separate. Each arm starts twice per block and
once at each position across blocks. Stop after these eight
pairs. Preserve every miss. Changing the workload or drawing
another block after a gate failure creates a different study.

Require the same selected address within ten chart steps,
exact coefficient and weighted-head words, exact field means,
and all eight final residues per packet. Record signed error
before rounding and verify the complete phase addition against
the individual head and mean phases. Check actual output level,
scale, coefficient representation and degree with the existing
B127 read helper. This gate tests the two modular outputs.
The CRT product remains 29,041 and does not cover the full
signed feature numerators.

Measure two complete prepared-input local CPU paths using
`GOMAXPROCS=2`, `GOGC=100` and `GOMEMLIMIT=2000MiB`.
The timed region includes all 32 or 16 rotations and raises,
every needed field projection, all 32 external products, and
the mean initialization and head fold. Preparation, decryption,
hashing and data copying for diagnostics are outside. Retain
the wall durations, CPU durations, allocated bytes, distinct
bank bytes and prepared input bytes. Use paired medians and
show both key blocks. Local timings are diagnostic. To retain
a practical component tradeoff, require the exact gate in both
arms, at least 5% lower median paired CPU and improvement in
both key blocks. A lower latency paired with the larger key is
a tradeoff. The `9×5` bank itself is expected to grow from
123,863,080 to 206,438,440 serialized bytes. Charge this
increase, and keep both the input-range debt and complete
packed CKKS comparison open after any narrow pass.

[B124 bank witness](124-bundled-coefficient-fields.md) ·
[B127 frozen cut](127-prepared-field-value-dot.md) ·
[Packed CKKS contract](110-packed-attention-control.md)

## Outcome

Both profiles pass all eight paired packets. Per arm that
covers 512 selected lookup words, 512 weighted-head words,
and 64 final residues. Every shared mean word is exact and
the final phases exactly equal the modular sums of the head
and mean phases. The maximum final error is 0.00615 cells
for separate and 0.10810 cells for bundled. The decoder
boundary is half a cell.

| Measured or counted quantity | Separate `11×3` | Bundled `9×5` |
| --- | ---: | ---: |
| Final residues passing | 64/64 | 64/64 |
| Median process CPU, ms | 936.730 | 737.280 |
| Median allocated bytes, online | 14,080,768 | 11,412,992 |
| Rotations and ring raises each | 32 | 16 |
| Static blind rotation digit units | 96 | 80 |
| External products | 32 | 32 |
| Reusable serialized key bytes | 124,125,320 | 206,700,680 |
| Prepared bytes per pair | 17,086,588 | 17,086,588 |

The paired median CPU ratio is 0.782869. Its range is
0.777233–0.788250 and the key-block medians are 0.782869 and
0.782921. Separate-first and bundle-first medians are 0.785669
and 0.780829. The paired median absolute change is −204.473 ms.
Issuance is shared and has median 33.274 ms CPU. Both banks
are present in the measurement process. Their byte counts
reflect distinct per-arm deployment dependencies. Allocation
churn and reusable key bytes do not measure resident memory.

This passes the frozen component timing and precision gates,
with additional serialized key material of 82,575,360 bytes.
The two profiles intentionally differ in lookup decomposition
and bundling. The result is about these complete profiles.
The signed integer range still exceeds the two-field modulus
on all 32 clear feature values in the eight observations.
The packed CKKS cut evaluates 64 real features and up to
eight distinct queries at once. The two-field timings alone
cannot be used to rank their latency or security.
[Raw](../../benchmarks/batch-128-deep-field-value-raw.json) ·
[Exact replay](../../benchmarks/batch-128-deep-field-value-replay.json)
