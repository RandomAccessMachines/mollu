# Batch 176 · Isolate the shared-power dot error

Frozen 2026-12-03 KST before measuring, after the B174 failed gap
pilot at `9d5ab731` plus the B174 implementation. The intended
normalized query/key dot is unchanged. Test whether reserving the
large product scale through all three additive folds avoids enough
rounding to meet the existing 1e-5 complex gap contract.

Use the exact B174 shared prefix, input encoding, pinned Lattigo
secret and error samplers, and the same B132/B154 32-pair packet and
disjoint warmup. For each of three fresh secret
draws, both paths consume the very same query, previous and current
key ciphertexts and the same realized relinearization and Galois keys.
Issue the necessary Galois keys at Q19, allowing the stock path to
restrict them at its Q18 execution level. Key work, scale and
representative conventions are otherwise unchanged.

Stock applies relinearized multiplication, rescale, then rotations
256, 512, and 1024 and their additions as in
`projectionIngressDot`. Delayed applies the same folds before the
same single rescale. The exact reference accumulates integer F20
products for each partially folded slot, then converts from F40 to the
declared per-head normalized coordinate. Check terminal reference
equality against the public gap in every slot. For each intermediate
sample inspect the complex residual relative to the clear partial
sum and the locally injected residual relative to the immediately
preceding decoded ciphertext. These measured residuals include
decoding effects. A large residual at a fold is evidence for a
switching-boundary mechanism in this execution.

The delayed branch earns a continued implementation only if it meets
1e-5 on both packets in all three key draws and lowers the worst
terminal residual in every draw. A failing sampled gate, a missing
checkpoint, nonfinite value, metadata mismatch, or changed input
fingerprint prevents promotion. Preserve the result after the three
planned draws. This is a correctness diagnostic with no comparative
timing. Price the three cap upgrades and the surviving bank advantage
independently. A passing dot would still need to feed the actual first
block before any performance result.
[Failed complete pilot](174-paired-first-layer.md)
