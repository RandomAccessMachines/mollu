# Batch 139 · Encrypted bin-local BGV pilot

Frozen against `8bacfbc` before the first native run. Test
whether the F25 field reduction closes the numerical gate of
the complete B136 terminal cut. Keep the original three Q
primes, single P prime, degree 16,384, direct native BSGS,
per-level keys, two-row layout and mask-before-cross-row
broadcast. Replace only the plaintext prime, bin-local
coefficient table, prepared operands and output denominator
with B138's exact F25 representation. Use one fresh key
draw, the frozen repeated warmup and all 32 B132 query pairs.

The issuer supplies encrypted low and high one-hot nibble
selectors, four right operands and the mean. It derives the
bin and normalized gap from the same clear gap word. A sample
passes if every slot agrees at every exact stage with the
independent plaintext oracle. The output at scale one and
level zero is a centered integer divided by `2^25`. Its
maximum scalar error against the B132 feature reference may
not exceed `1/2000`. Measure the residual at the pre-rescale
weighted product, post-rescale product, row-local additive
gather, public mask and broadcast separately. Archive failed
stages as well as the first failure. This trusted diagnostic
uses decryption and has no online timing interpretation.

The B137 paired-complex terminal control is the practical
target. The direct BGV bank is a numerical diagnostic because
its one-packet aggregate wire is already higher. If the direct
profile passes, a separately identified composed lookup may
replace the six Q2 rotation keys with two. If a stage fails,
derive a change specifically for that stage before another
run. Production of the issuer factors from encrypted data,
encryption-error tails, matched security and an encrypted
consumer are separate obligations.

[B136 schedule and original profile](136-nibble-table-fold.md)
· [B138 field and precision](138-bin-local-field.md)
· [B137 comparison](137-complex-panel-control.md)
· [Halevi–Shoup, §6.3](https://www.shoup.net/papers/matmul.pdf#page=15)
