# Independent review of Batch 017

Reviewed the frozen same-key projection protocol, code at
`0d8050343f519ae04142124ecd78bc7bfc5a04d7`, the Lean statement and
witness, and both independent draws in the archived CPU campaign.
The deployment uses ring degree 32768, 128 complex slots, and
two refresh and projection cycles.
The review replayed receipts and exact arithmetic. The full-ring
measurements were collected by the campaign runner.
[Protocol](../batches/017-key-prefix.md) ·
[Campaign](../../benchmarks/batch-017-capped-key-prefix/campaign.json)

## Consumer levels and key material

The pinned Lattigo DFT caller evaluates one encoded factor at a
time. Its hoisted baby rotations run at the smaller of the factor
and ciphertext levels. The giant steps and direct path can also
limit their level by the output. These levels agree in the frozen
pipeline. The DFT rescales after each group, CtS then conjugates
and repacks at level 14, and StC starts at level 6. The first
EvalMod power can multiply at level 14 before rescaling. The
projection starts at level 3. The manifest uses the maximum over
all calls for one compatible key identity. Native key 15873
serves Trace at level 16 as well as the suffix at levels 14 and
6. Native key 7937 serves the projection and also a higher CtS
factor, so the projection level alone would under-cap it.
[Pinned DFT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go) ·
[Pinned linear evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go) ·
[Inventory and counterexamples](../../benchmarks/batch-017-key-prefix-oracle.json)

A too-short key can make the hoisted native loop index beyond its
rows. The ordinary gadget product clamps its level to the key
level, while the caller may still add and permute at its requested
level. The implementation checks the key bounds before either call
path. It validates the expanded two-component singleton shape and
copies the retained rows and all active Q and P0 limbs into fresh
allocations. It verifies the original serialized parent by its
hash and generates a separate child receipt. The worker opens only
its declared materials. Matching dimensions and fingerprints attest
to the actual experiment's serialization and trusted issuer
relationship. The keys carry residue arrays rather than their own
ordered prime definitions, so the public parameter and manifest
binding still matters.
[Pinned gadget evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) ·
[Pinned automorphism evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go) ·
[Issuer and binding](../../experiments/ckks/minimal_pipeline_keys_test.go) ·
[Prefix implementation](../../experiments/ckks/minimal_pipeline_key_prefix_test.go)

I reconstructed each cap from the old full-size consumer union
and compared the result with the new manifests. Each capped arm
has 28 identities, with 13 projections per draw. Every projection
matched the maximum caller level, exact ordered Q/P prefix, row
count and modeled serialized size. Its receipt matches the
realized parent digest in the corresponding full arm while its
own digest differs. Keys outside the projection list match within
each full/capped pair. The low bridge and realized one-P aggregate
return match across all four arms in each draw. No new compressed
format or independent key material enters this comparison.

## Exactness and sampled precision

The Lean result uses the identity of direct restriction and
two successive restrictions. It compares both components'
active dot products and deterministic lowering at the same
caller level. The types distinguish the retained P ring from
each Q ring. I recomputed the proper-cap fixture modulo
$13,17,41$. The two P residues are $4,7$, which lift
as $4,-6$, and the Q results are $(1,0)$ and $(8,32)$.
Changing one retained P value changes the latter component's
first result to $6$. The evaluator's active-level digits,
inverse and representative lift must match across the two
views. The proof establishes arithmetic equality under that
interface. The expanded on-disk representation, machine
arithmetic and consumer discovery are checked separately.
[Frozen statement](../batches/017-native-key-prefix-spec.md) ·
[Lean proof](../../Mollu/NativeKeyPrefix.lean) ·
[Witness](../../experiments/ReferenceNativeKeyPrefix.lean)

In the two full-ring draws, every paired projected ciphertext
digest agrees within each full/capped Trace family in both
cycles. There are sixteen such output comparisons over eight
two-cycle pairs. Cycle two uses that worker's actual cycle-one
output. The largest absolute complex error was
$8.434\times 10^{-7}$ in both native arms and
$1.0792\times 10^{-6}$ in both mixed arms. All outputs met
level 2, scale $2^{31}$, and the $2\times 10^{-4}$ error
threshold. These are end-to-end ciphertext and decoding
comparisons. The cap campaign does not include a separate
full-ring intermediate phase trace.
The small tests exercise direct, hoisted, and relinearization
paths at their active prefixes and reject an insufficient cap.
[Small encrypted checks](../../experiments/ckks/minimal_pipeline_key_prefix_test.go) ·
[Cycle receipts](../../benchmarks/batch-017-capped-key-prefix/campaign.json)

## Footprint and timing disposition

I recomputed these figures from the raw manifests and worker
records. Key coefficients are counted from the loaded dimensions.
Serialized sizes include framing. Heap is after collection
following load, and RSS is the process high water through online
execution. The latter two medians are over two isolated workers
per arm.

| Arm | Coefficients, MiB | Serialized bytes | Post-load heap, MiB | Peak RSS, MiB |
| --- | ---: | ---: | ---: | ---: |
| Native | 3988 | 4,181,870,832 | 4200.294 | 5271.469 |
| Capped native | 3188 | 3,342,981,504 | 3400.204 | 4469.148 |
| Mixed | 3868 | 4,056,035,472 | 4089.788 | 5200.164 |
| Capped mixed | 3068 | 3,217,146,144 | 3289.699 | 4400.219 |

Capping saves 800 MiB of live coefficient payload in either
family. Against its own full-prefix control, each arm saves more
than 20% of coefficient payload and has lower observed post-load
heap and RSS in both draws. At equal cap policy, mixing Trace
saves 120 MiB, or 3.76%, against capped native. These are
worker measurements. The paired issuer still generates, writes
and reads each full parent. Production cap-only issuance cost
remains unmeasured.

The capped schedule inventory gives $3188-20k+100b$ MiB for
the seven Trace choices with the one-P return, where $k$ is the
number of grouped choices among the six non-shared steps and $b$
chooses grouping at the first step. Replacing any of the other
six one-P keys saves 20 MiB. Grouping the shared first step adds
133 MiB and permits the suffix's one-P key to drop from 153 to
120 MiB. The 128 schedules have minimum 3068 MiB. All-grouped
would occupy 3168 MiB under the same policy, a model result in
this batch. No schedule reaches the 2869.2 MiB bound for
10% below capped native with this fixed layout, partition and
basis catalog. The bound excludes independent representation or
gadget changes.
[Exact inventory](../../benchmarks/batch-017-key-prefix-oracle.json)

Both full-ring key draws used the paired timed fixtures and
reverse arm order recorded in the protocol. The diagnostic median
paired capped/full online ratios were 0.993591 for native and
0.996629 for mixed. Capped mixed divided by capped native was
0.955477. These ratios describe the excluded run. The execution
validator bound 16 samples to the exact prepared executable and
campaign hash. The 255.358-second run had 127 observations and
a maximum sampling gap of 2.1204 seconds. The reservation
covered the run. The Prune acknowledgment in Herdr's
`default` session covered heavy work under the Prune
workspace's control. The observer detected four competing
Chrome renderer observations at 87.3–140.3% reported CPU,
including one during an online span. Timing remains ineligible
under the frozen rule. The footprint report retains that
execution context and the original process high-water
measurement boundary.
[Expected launch and reservation](../../benchmarks/batch-017-capped-key-prefix/expected.json) ·
[Observer](../../benchmarks/batch-017-capped-key-prefix/observer.json)

## Security and contribution

An evaluator receiving only projected material sees deterministic
restriction of the compatible full-key transcript. This permits
conditional postprocessing of a full-transcript security claim in
the same game. Related-key security for the bridge cycle, Galois
and relinearization keys, and the extra basis in mixed Trace remains
open. A separate generation path for capped keys would need its
own equivalence argument. The scope of the experiment is
exactness and deployment footprint for this pipeline.

Joo et al. already describe level-aware rotation keysets for
bootstrapping and neural inference. Hwang, Seo, and Song adapt
gadget decomposition to the switching level. Batch 017 keeps
the selected decomposition, parameters and retained
coefficients fixed. Its evidence is a pinned implementation
and workload-level measurement with a realized-parent control,
including Trace and suffix sharing and relinearization.
[Joo et al., §§5.3–5.4 and §6.4.2](https://doi.org/10.3390/s25144320) ·
[Hwang, Seo, and Song, §4](https://eprint.iacr.org/2023/1328)

## Reproduction

```sh
python3 -m experiments.key_prefix_oracle \
  | diff - benchmarks/batch-017-key-prefix-oracle.json
python3 - <<'PY'
from pathlib import Path
from experiments.execution_provenance import inspect_execution

bundle = Path("benchmarks/batch-017-capped-key-prefix")
receipt = inspect_execution(bundle / "observer.json", bundle / "campaign.json")
assert receipt["samples_bound_to_execution"] == 16
assert receipt["eligibility_failure"] == "observed competing processes in timing window"
PY
```
