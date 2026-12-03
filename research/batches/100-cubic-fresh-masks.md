# Batch 100 fresh-mask test of the two-digit small lookup

Frozen on 2026-12-03 KST before launching a second encrypted
run with the unchanged Batch 097 binary. Batch 099 shows that
the previous independent-maxima error budget is pessimistic
for the actual two-token output contractions. Test whether
the two-digit degree-1,024 small bank survives the resulting
joint finite-output budget on two new independent secret draws.
Use the exact same public inputs and table. The public roster
is repeated, and the masks, input noise and banks are fresh.
[Joint norm](099-cubic-joint-noise.md) · [Unchanged encrypted procedure](097-interleaved-cubic-lookup.md)

Use the same binary and process settings as Batch 097, with
a new exclusive-create destination. Keep the other arms only
as diagnostics from the existing runner. The primary candidate
must meet all sampled feature gates, keep every displacement
within ten coarse steps, and fit the `5e-4` feature
budget after charging the exact Batch 099 clear bound and the
outward rounded joint alias model using independent *fresh*
lane maxima from the new observations. Do not reuse the
earlier noise samples or round down the finite bound. Report
the remaining margin before any real return. Preserve all
observations even if the stopping gate fails for only one
draw. There is no comparative timing or security claim.

If both fresh draws qualify, keep the two-digit small bank
as the candidate for a priced return. Otherwise retain the
three-digit profile where its bounds apply and identify which
precondition failed. In either case the activity is a limited
mask replication on a fixed public roster. The pointwise
address and noise tails over the cryptographic distribution,
joint secrecy and a complete layer remain open.

## Outcome

Both new draws have disjoint packet and bank fingerprints from
Batch 097. All 432 encrypted observations completed. The two-digit
small-ring profile passes the sampled feature check in both draws
with peaks `3.1615e-5` and `7.2681e-5`. Charging fresh lane maxima
through the full finite contraction gives conditional sums
`4.4660e-4` and `3.7606e-4`. The lane errors are also within the
separately stated Batch 099 future caps. These calculations do
not replace the address gate. The maximum displacements are
eight and twelve. In draw one, `model:478:375:4` selects
coarse exponent 2 from nominal −10. The other layout and the
three-digit control use the same mask and share this miss.

The fresh ten-step gate fails. The missed sample's true distance
to the selected center is about 0.41483, within the conditional
`7/16` local interval. This explains how the accuracy check can
pass while the stronger stopping rule fails. The appropriate
next test is the address rounding itself. The two draws repeat
the same public roster. Batch 099's separate four-draw protocol
on a new public roster remains unexecuted.
[Fresh observations](../../benchmarks/batch-100-cubic-fresh-masks-raw.json) ·
[Bound projection and gate](../../benchmarks/batch-100-cubic-fresh-masks.json) ·
[Independent review](../reviews/batches-099-100-independent.md)

```sh
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B097_FIXTURE=../../benchmarks/batch-097-interleaved-cubic-fixture.json \
  MOLLU_B097_RECEIPT=../../.check/b097/fresh-b100-raw.json \
  ../../.check/b097/quantized.test -test.v -test.run '^TestBatch097InterleavedCubic$')
python3 -m experiments.stories_cubic_fresh_masks \
  --verify benchmarks/batch-100-cubic-fresh-masks.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_cubic_fresh_masks \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-100-cubic-fresh-masks.json
```
