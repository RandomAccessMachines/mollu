# Batch 067 early rescaling fails the single-query output contract

The five layouts pass the small encrypted regression. On the
pretrained FFN the standard one-query E′ diagonal arm passes
all 32 qualification rows. It reaches an absolute complex
backend error of 2.10e-5 on the held-out cohort, with 0.7175%
aggregate original-model error. The two-shard repeated-slot
arm clears its full physical-orbit projection check for
calibration row 5. Its first failing output word is slot 15,
with complex magnitude error 0.00050980541 against the 0.0005
gate. The loop stops at that word and never measures the
maximum over the other output coordinates.
[Frozen protocol](../batches/067-single-query-trace-ffn.md) · [Failed receipt](../../benchmarks/batch-067-single-query-qualification-failed.json) · [Command log](../../benchmarks/batch-067-single-query-qualification-failure.txt)

Stop the preregistered campaign. The candidate coefficient
and compact arms did not run at target dimensions. There is
no whole-workload timing comparison. The two arms that loaded
keys serialized 231,756,414 bytes for E′ and 113,258,526 bytes
for the repeated slots. Those measured sizes reflect the
qualification banks and are insufficient to adopt the failed
scheme. The other three arms have planned key caps and prepared
operand sizes only. No joint-security claim follows.
[Independent review](../reviews/batch-067-independent.md)

The threshold was enforced after the nonlinear and down
stages. The passing projection check alone cannot locate the
cause. Rescaling before a 64-way sum subjects the summed
components to rounding and key switching at the lower scale.
The same rounding budget need not suffice after polynomial
activation and the final complex extraction. Forming the sum
before its single rescale is a separately testable schedule.
It raises the trace and compact conjugation key caps and
keeps the workload, modulus chain and error gate fixed.

The fixture, source bundle, executable digest and first
recorded failing slot are retained. A fresh encryption and
key draw need not reproduce that exact residual.
[Reproduction and fixed rows](../batches/067-single-query-trace-ffn.md)
