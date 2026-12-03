# Specification of the encrypted RMS feature readout

Frozen on 2026-12-04 KST before proof development. B249 arranges
query, feature and head indices as `q + lanes*f + lanes*features*h`.
The encrypted head fold gives the same ideal feature in every
head block. It is then sound to fold across all feature offsets
without masking a wrap to another head block.

Add `Mollu.FeaturePanels.feature_rotation_mod_head_block`, with
natural numbers `lanes features heads q f h r`, assumptions
`q < lanes` and `0 < features`, and conclusion

```lean
((slot lanes features q f h + r * lanes) % (lanes * features * heads)) %
    (lanes * features) = q + lanes * ((f + r) % features)
```

The lemma concerns the exact cyclic coordinate after taking one
head block's offset. A positive number of head copies is required
to interpret the arithmetic as a physical slot layout. Instantiate
32 lanes, 64 features, four head copies, and the six power-of-two
feature shifts for the B249 circuit. The unchanged `head_rotation`
theorem describes the preceding head fold. The phase of rotations,
replication after key switching, rescaling, complex error and
encrypted implementation correspondence remain executable checks
or assumptions. The statement gives neither a norm contraction
nor a numerical error bound.
