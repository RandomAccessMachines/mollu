# Decision · Keep cross-prefix reuse and price protected slab batches

| Handoff | Evidence | Decision |
| --- | --- | --- |
| Verification → Optimization | The favorable B339 model with 192 persistent slots and free active transfer still needs 16,516,120,576 B beyond the 5% ceiling. B340 changes source identity with fixed visits and saves 29.19% against B337 at the 768 MiB policy budget. [B339 lower bound](../reviews/batch-339-independent.md) · [B340 source and replay](../reviews/batch-340-independent.md) | Close scheduling refinements with the old identities. Advance the source-bound slab representation to actual arithmetic. |
| Discovery → Verification | The selected F12 hidden interaction raises held loss by 6.91% against the strong calibrated control and returns 1,610 correct cases versus 1,612. Its signed words fit the sampled field. The independent full-system fits reproduce the decision. [Fit result](../batches/341-hidden-cross-classifier.md) · [Independent check](../reviews/batch-341-independent.md) | Stop on utility before ciphertext phase or timing. Retain the measured B322 terminal transaction. |
| Verification → Integration | B342 delivers matching canonical QP and Q words through one native lowering, with the same realized rows and two fresh draws. The Lean result checks the auxiliary address rule, and the pinned Prune CPU test supplies a distinct whole-prefix control. [Native correspondence](../batches/342-prefix-slab-native.md) · [Independent review](../reviews/batch-342-independent.md) | Keep the isolated CPU reference. Require bounded fused dispatch, actual transfer accounting and peak live memory before considering a runtime default. |
| Optimization → Verification | B343's guarded descriptors reduce stock arithmetic calls by 35.20% against a 90% gate. Even with unlimited descriptors, adjacent overwrite dependencies force at least 1,165,692 calls under the frozen event and buffer semantics. [Exact scheduling result](../batches/343-prune-dispatch-coalescing.md) · [Independent review](../reviews/batch-343-independent.md) | Close the unchanged-victim descriptor schedule. Price a protected active batch inside the key cap before evaluating its CPU runtime. |
| Prune lead → Mollu integration | The Herdr source handoff at `92f74869e20f9c9b07b7cb6cd7938004769234ed` identifies one contiguous span per `View` and one backing per `GadgetPrefix`. A resident one-slab call is `CPU.Gadget` over one prime and one digit, with accumulation across every row and the existing final P lowering. `Upload` also accepts one contiguous source and destination. [Device boundary](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/device.go#L27-L83) · [Whole-prefix control](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/backends/rnsckks/key_prefix_test.go#L56-L130) | Use whole-prefix rotations and relinearization as the strongest pinned resident control. A fused resident call needs per-digit/prime references and ownership through completion. Preserve Prune's defaults. |

The next experiment reserves bounded transient slab storage
inside the existing cap. Price the change in dispatch count, slab
uploads, staging and persistent reuse on the same demands. A
passing plan warrants one CPU differential and complete switch
comparison with native whole-prefix and active backing. A direct
Lattigo host control can borrow an entire fitting set of slices
for `GadgetProductHoistedLazy` and `ModDown`; the borrows need to
remain resident through completion. The Prune pin currently needs
repository access. The archived Mollu trace and exact replay run
independently of that source checkout.
