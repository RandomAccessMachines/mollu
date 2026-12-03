# Attention successor handoffs

The Mollu base was `9d5ab731e92696afce53127517e492f8062ab7f9`.
The published Prune source comparison is pinned to
`92f74869e20f9c9b07b7cb6cd7938004769234ed`. The shared backlog is
the [agenda](../agenda.md). The candidate registry and linked raw
receipts carry the evidence. This record connects the assignments
and their next gates. The Prune lead participated through the
existing Herdr workspace using a read-only inspection of the
sibling checkout and a public reference.

| Sender → recipient | Ownership and disposition | Result and gate |
| --- | --- | --- |
| Integration → Optimization | B172 and B175 owned refresh pricing and phase correspondence in isolated branches `research/b172-refresh-continuation` and `research/b175-retag-screen`. Independent Verification reviewed both replays. | The realized Q0 and scale reject stock refresh configuration. The corrected period fails native accuracy. The reversible retag works and its frozen lower-cost fit fails. Preserve the closed profiles and require a lower bank and a stage-bound precision screen before another native refresh. |
| Optimization → Discovery | B173 owned the protected-coordinate alternative in `research/b173-protected-coordinates`. The author and independent verifier exchanged exact words and bounds directly. | The distinct rank-64 trace packing reaches the real 2,048-feature projected cut with ideal gain. The ordinary scalar deletion and gain route is defeated by the finite witnesses and paid bank. A protected sign output on both witness phases is the next smaller falsifier. |
| Integration → Verification | B174, B176 and B177 owned the compiled model cut in `research/b174-first-pair-layer`. A separate reviewer checked the 512² public pairs, method and raw receipts. A second independent reader checked the B177 source and results. | B174's shared arm failed. B176 attributed the sampled error with common input and key material. B177 passes the actual successor after the repair and misses the complete latency target. Retain the composed control and the repaired serialized option. |
| Prune Optimization → Mollu Integration | Prune's lead inspected the published compiler and execution backend while the Mollu branches continued. | Compare a new fan-out schedule with explicit common-subexpression elimination and hoisting. Stock graph duplication gives a weak control. Until a complete CKKS continuation with matched layout works, use Prune as the operator-chain and packing reference rather than a timing comparator for B177. |
| Resource Scheduler → both projects | Reuse one per-host allocator and the live Herdr admission channel. B177 held an exclusive lease after a prospective 180-second Prune acknowledgment. Other research workers postponed heavy checks. | No bound-observer receipt exists for this specific driver. Preserve the four paired measurements as diagnostic. Confirmatory use requires a separately bound execution. No workers were started as permanent services. |

[Independent mathematical and experimental review](../reviews/batches-172-174-independent.md) ·
[Batch decisions](../decisions/batches-172-177.md) ·
[B177 compiled source and raw observations](../batches/177-delayed-first-layer.md)

## Shared application contract

For a two-token Stories260K comparison, begin at the projected
encrypted Q/K/V and pre-attention skip. At the pinned Prune revision,
the default separate-row path exposes `attention_mixed`. The explicit
`-paired-attention` path exposes `attention_paired` at position one
and uses 512 logical slots with history rows half a period apart.
Four K/V heads expand to eight query heads by the model's GQA map.
The public model driver constructs Q/K projections at their
trained rotary positions with the required query normalization.
Mollu's B177 fixture uses 32 independent token pairs at N=32,768
with independent issue levels for the compared constructions.
Match the public tensors and model arithmetic first. Both Prune
states precede W_O. Compare after W_O, skip,
MLP RMS, projection and SwiGLU. Include W_O, mask uncontracted
head lanes before a consumer reads them, and charge any layout,
level, or scale changes. Encrypt separately for each representation
when ring parameters differ. Do not imply identical keys or
matched security across those profiles.
[Public paired layout](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/models/calibration/paired_attention.go) ·
[Public packed model path](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/models/calibration/packed.go)

## Prune Optimization handoff

The public compiler's common-subexpression elimination merges the
15 duplicate baby rotations in the first MLP's W1/W3 projections
when both outputs remain live in one graph. The stock checkpoint
execution compiles the slices without this pass. The structural
counts on the declared 512-slot plan with baby step 16 are 58
rotations in the stock route and 43 with explicit optimization,
with the same union of 29 rotation keys. The two transforms need
470 plaintext products, 468 additions and two rescales. A further
native hoist could share decomposition of the 15 baby rotations
while retaining their 15 gadget products. Use explicit CSE and
native hoisting as strong comparators. With a fully retained key
bank, repeated lookups alone do not increase uploaded key bytes.

The remaining scheduling question concerns peak live values while
jointly accumulating W1 and W3. A baby-major traversal can consume
the shared rotation in both sums before releasing it. Require exact
same-basis comparisons, sampled all-slot precision through
SwiGLU, and measured lifetime, key transfers and latency before
adopting. Privacy and CUDA device accuracy remain separate gates.
The published Prune CPU horizon is a different workload and ring.
Pending target-ring and device validation stay with Prune.
[Compiler optimization](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/compiler/optimize.go) ·
[Linear lowering](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/compiler/linear.go) ·
[Public CPU horizon receipt](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/benchmarks/results/packed-attention/resident-prefix.json)

### Encrypted two-output control · Reviewed

The Prune lead ran the minimal two-output fixture in an isolated
archive of the public revision. Mollu independently reran it on a
fresh archive. At N=1,024 and 32 slots, explicit CSE executes
rotations `[1,2,16,16]` instead of `[1,2,16,1,2,16]` and retains
the same three key identities. Both outputs are byte-identical
with the same ciphertext and keys, including the original and
post-CSE scheduling variants. The two prepared/reuse runs check
every slot against the clear diagonal reference, with maxima below
1.75e-10. The modeled peak rises from four to five live
ciphertexts. Prune's existing memory scheduler does not reduce
that peak in this fixture. Its observed product-pool reserve at
return remains 128 KiB in each variant. Runtime peak, key reloads,
device correctness and latency remain unmeasured.
That adverse liveness witness focuses the next experiment on
actual scheduling and memory instead of claiming another rotation
reduction. The sibling working tree and its publication state
were left under Prune's ownership.
[Prepared/reuse test source](../../experiments/quantized/testdata/prune/pinned_two_output_rotation_test.go.txt) ·
[Native fixture receipt](../../benchmarks/prune-pinned-two-output-rotation-cse.txt)

From the Mollu root with cached Go modules, use a local scratch
archive so the public Prune checkout remains read-only:

```sh
set -o pipefail
mkdir -p .check
scratch=$(mktemp -d "$PWD/.check/prune-cse.XXXXXX")
mkdir "$scratch/source" "$scratch/tmp"
pin=92f74869e20f9c9b07b7cb6cd7938004769234ed
git -C ../prune-fhe archive "$pin" | tar -x -C "$scratch/source"
cp experiments/quantized/testdata/prune/pinned_two_output_rotation_test.go.txt \
  "$scratch/source/compiler/pinned_two_output_rotation_test.go"
python3 tools/research_resources.py run --owner prune-cse --kind verification --cpu 2 --ram-mib 3072 -- \
  env GOTOOLCHAIN=local GOPROXY=off GOSUMDB=off GOMAXPROCS=2 GOMEMLIMIT=2GiB \
  GOTMPDIR="$scratch/tmp" go -C "$scratch/source" test -p 2 -timeout 25s -count=1 -v \
  ./compiler -run '^TestPinnedTwoOutputRotationCSE$'
```
