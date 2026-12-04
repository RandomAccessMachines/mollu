# B343 independent review · Fixed-slot descriptor partition

Review scope frozen December 4, 2026 KST from `22175bb`. For the fixed demand and upload-overwrite sequence of one gadget, model each dispatch as a contiguous interval of descriptors that consume their original key slots together before any ensuing overwrite. Apply the 32-descriptor cap and require each slot generation to remain live. The theorem target is minimum nonempty dispatches by taking the longest feasible prefix at each step under these conditions. Check it against independent stock events and exact tiny arithmetic. Changed page residency, copied key payload, interleaved transfers inside a dispatch, and changed gadget order lie outside this comparison. [Frozen B343 contract](../batches/343-prune-dispatch-coalescing-spec.md)

## Minimum for the fixed descriptor semantics

An interval is feasible if it lies within one gadget, respects the descriptor cap, and none of its uploads overwrites a slot generation referenced earlier in the interval. Every subinterval of a feasible interval is feasible. Let the first maximal feasible prefix end at position g. Any partition's first batch must end at or before g. Replace the batches through g by that maximal prefix, retaining the suffix of any original batch that crossed g. This suffix is feasible, and the replacement uses at most the original number of batches. Repeating on the remainder proves that maximal feasible prefixes attain the minimum. The implemented overwrite, length and end guards are exactly the ends of these prefixes. The theorem concerns one slot generation per descriptor and a single atomic consumption at dispatch. It supplies no call bound for a different transfer or cache contract.

## Independent checks

Reviewed `fbc8422` and receipt SHA-256 `bfb1e2764b761d9719798a4e0f0449c61baef0833f47d63c56a5bdd9d4c067ab`. My stock pager uses forward occurrence queues, independent of the descriptor partition. It reproduces the full page/victim event digest and the unchanged 1,233,577 uploads costing 5,173,996,945,408 key bytes at the 192-slot peak. The 1,823,114 arithmetic calls become 1,181,412, a 35.198% reduction against the frozen 90% gate. The separate flush counts are 1,155,243 overwrites, 15,827 full tables and 10,342 gadget ends. There are already 1,155,145 adjacent forced cuts inside gadgets. With 10,547 gadgets those cuts alone require 1,165,692 dispatches, regardless of the table-length limit. [Exact receipt](../../benchmarks/batch-343-prune-dispatch-coalescing.json) · [Independent checker](../../experiments/review_b343_descriptor_intervals.py)

The ledger separately charges 29,169,824 descriptor bytes, 512 B of descriptor storage on each host and device, and one 4 MiB host gather buffer. The 2,467,154 source reads by contiguous range, their gather writes, and the existing key transfer are likewise accounted for. A real backend must ensure completion before the referenced slot can be overwritten and before descriptor or gather storage is reused.

The independent four-coefficient toy follows the slot generations at limits two and 32, accumulates the signed products for both components before lowering, and agrees with the exact final centered quotient. Its first pending overwrite substitutes stored first-component words `[60,27,66,40]` for `[47,51,74,37]`. The slot number alone cannot establish the identity of a pending operand. This reviewer ran exact arithmetic and the public stock replay on Darwin ARM64 with Python 3.12.12 under the local allocator. The result contains no native timing, GPU transfer, or physical peak measurement. [Batch report](../batches/343-prune-dispatch-coalescing.md)

```sh
python3.12 -B -S -m experiments.review_b343_descriptor_intervals
```
