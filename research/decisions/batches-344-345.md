# Decision · Qualify protected slab batching for same-key timing

| Handoff | Evidence | Decision |
| --- | --- | --- |
| Optimization → Verification | With 160 persistent and 32 charged active slots, B344 uses 25.28% fewer modeled key-upload bytes than B337 and 96.68% fewer modeled arithmetic calls than immediate B340. It uploads 5.52% more key bytes than B340. Independent interval selection and a fragmented-slot oracle reproduce the result. [Trace and cost](../batches/344-prune-reserved-batch.md) · [Independent review](../reviews/batch-344-independent.md) | Advance one protected-slot candidate. Include all separately contiguous transfers and descriptor backing. |
| Verification → Integration | B345 matches complete native rotations and complex outputs on the extended deck with the exact 64-Q/16-P basis at reduced degree. The original deck stops on missing eviction coverage. The extended deck exercises evictions, flips slot ownership without recopying and rejects a poisoned batch before changing the accumulator. [Native report](../batches/345-cpu-descriptors.md) · [Independent review](../reviews/batch-345-independent.md) | Retain the sampled native correspondence. Charge the actual source-key, digit, accumulator and descriptor allocations separately from the protected slots. |

Freeze a same-key CPU workload at a realistic modulus depth.
Time a complete matched switch chain with native whole-prefix
and active provisioning and a strong direct Lattigo control.
Use the realized slots and all copies, preparation and lowering.
Measure the key buffers, other live scratch and peak process
memory independently from correctness. Keep full application
benefit provisional until a matched chain consumes the output.
