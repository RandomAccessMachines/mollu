# Consumer-derived native key prefixes

An expanded Lattigo one-P key has one gadget row per Q prime.
Each row stores two components over the same Q/P basis. For the
fixed singleton decomposition, a switch requested at Q level
$\ell$ reads exactly rows $0,\ldots,\ell$, Q limbs $0,\ldots,\ell$,
and the matching P0 limbs. Let $L_k$ be the maximum level across
all public consumers of realized key $k$. A worker can store
the restriction of that same key to $L_k$ and retain its ordinary
evaluation parameters. [Frozen protocol](../batches/017-key-prefix.md)

## Exactness and scope

Let $\pi_\ell$ retain ordered rows and Q limbs through $\ell$ and
preserve P0. For $\ell\le L_k$, the two active banks agree
componentwise:

$$
\pi_\ell(\pi_{L_k}(K_k))=\pi_\ell(K_k).
$$

The Lean theorem compares the dot-product accumulator and one-P
lowering for the same active digits, P-to-Q lift, and inverse of P0.
It permits an arbitrary deterministic representative lift at the
active level. A proper modular fixture keeps a nonzero P correction
and shows a changed output if a retained P residue changes.
[Frozen formal claim](../batches/017-native-key-prefix-spec.md) ·
[Lean theorem](../../Mollu/NativeKeyPrefix.lean) ·
[Exact witness](../../experiments/ReferenceNativeKeyPrefix.lean)

The Go issuer allocates fresh rows at the capped dimensions and
copies each retained Q and P limb. It records and checks the full
parent hash before projection. The isolated worker reads the
projected serialized representation into its own allocation. It
checks the key's orientation, ring dimensions, row shape, and
ordered basis against its exact prepared manifest. The manifest
merges all consumers of each compatible key before capping.
Direct and hoisted evaluation and relinearization are checked
on same-draw encrypted inputs at every active prefix of the small
fixture. The full deployment gate compares the serialized outputs
from both real cycles within each full/projected pair.
[Projection and regressions](../../experiments/ckks/minimal_pipeline_key_prefix_test.go) ·
[Manifest](../../experiments/ckks/minimal_pipeline_keys_test.go)

## Consumer levels and failure cases

CtS and StC use sequential encoded DFT factors. Hoisted baby
rotations run at the factor's input level, and each factor group
consumes one Q prime after its rescale. EvalMod's first square
can use the stage's starting level, 14 in this profile.
The projection operates at level 3. Trace uses level 16 and
native 15873 also serves suffix calls at 14 and 6. Keeping only
the prefix for either suffix call loses the Trace consumer.
Native 12589 can cap at level 6 because its consumer is the
first StC factor. The prepared suffix checks each Galois maximum
and the relin level, and the pipeline additionally checks all
native Trace keys at the raised level.
[Consumer extraction](../../experiments/ckks/minimal_suffix_test.go) ·
[Full Trace gate](../../experiments/ckks/minimal_pipeline_mixed_test.go) ·
[Exact inventory](../../benchmarks/batch-017-key-prefix-oracle.json)

In the pinned implementation, the hoisted gadget loop can index
past a too-short key. The unhoisted product clamps internally to
the key level while the caller can still operate on the requested
level. A sufficient consumer bound is therefore required on both
paths. A compressed PRNG-backed key, an altered auxiliary basis,
or a differently partitioned gadget needs a separate proof and
correspondence check. The Lean identity leaves real consumer
discovery, NTT/Montgomery representation, machine arithmetic,
Go ownership and serialization to the implementation evidence.
[Pinned gadget product](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go)

## Work, memory, and security

The coefficient payload of the retained key is
$16N(L_k+1)(L_k+2)$ bytes. The formula counts both components,
$L_k+1$ rows, $L_k+1$ Q limbs, and one P limb. It excludes
serialization framing, buffers, heap overhead and process RSS.
All active arithmetic and the polynomial work stay fixed. The
paired issuer still generates a full parent, writes it for the
control, and reads it back to form each unique capped key. Its
work measures comparison setup. Direct capped issuance remains
untested and has a separate distribution and equivalence obligation.

The isolated experiments release only their selected manifests.
A projected key is deterministic postprocessing of a compatible
full key under the same secret relation. Any simulation or
indistinguishability assumption for the full transcript would also
cover its deterministic projection with the same game interface.
There is no new such security proof for this joint related-key
transcript. The trusted comparison issuer holds both views and
shares realized materials between arms. The dense/sparse bridge
cycle, P0 and P0P1 exposures, rotations and relinearization remain
as in Batch 016. Both capped arms preserve full-depth exposures for
other keys. Sampled tolerance checks and bitwise paired equality
remain separate from any uniform decoded complex bound.
[Original transcript model](minimal-refresh-pipeline.md#joint-security-and-prior-art)

## Prior work

Per-circuit rotation keysets with level-specific generation are
already described by Joo et al. Hwang et al. explain prior active
modulus and key-dimension restriction, then change gadget width
and special modulus in their level-aware framework. This batch
holds P0, partitions and realized retained residues fixed. Its
contribution is the same-material exactness and measured key
inventory for this pipeline, including Trace and suffix reuse and
the conservative EvalMod relinearization cap.
[Joo et al., §§5.3–5.4](https://doi.org/10.3390/s25144320) ·
[Hwang, Seo, and Song, §4](https://eprint.iacr.org/2023/1328)
