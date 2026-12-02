# Minimal two-cycle refresh and projection

We compare two prepared Lattigo v6.2.0 pipelines at ring degree 32768
and 128 complex slots. The experiment measures two sequential refresh
and public projection cycles at the shared output contract. The
one-prime native Trace control deploys the same fixed-prefix
aggregate return specialization as the asymmetric grouped candidate.
Fresh return issuance and changes in the projection are outside the
comparison. [Frozen confirmation](../batches/015-full-pipeline.md)

## Pipeline contract

Each cycle makes an owned copy of its input and drops to the existing
level-zero boundary without rescaling. It runs ScaleDown and the common
dense-to-sparse bridge at $q_0P_0$. A compact sparse-to-dense return raises
the two components to all 17 ordered Q limbs, with preparation scale
$2^{47}$. It consumes one row in either arm. Native Trace uses the
one-prime basis and pinned in-place evaluator. Grouped Trace uses
$P=P_0\cdot786433$ and exact division at the indexed 14-row partition.
Each Trace step consumes the ciphertext from the preceding step.
Both hand off degree-one Q ciphertexts to the same one-prime
CoeffsToSlots, EvalMod and SlotsToCoeffs. The unchanged two-diagonal
application projects and rescales to level 2 and scale $2^{31}$.

In each key block the two workers start with identical serialized
ciphertexts. Cycle two receives the worker's own actual projected
ciphertext from cycle one. The shared clear reference is the public
original waveform under the projection applied twice in succession.
The worker records input and output hashes after timing. The issuer
independently decodes both cycles and checks finite maximum absolute
complex error at most $2\times10^{-4}$ and the declared level, scale,
degree, slot dimensions and representation. The acceptance routine
also checks that all required observations, inputs and keys exist.
[Pipeline code](../../experiments/ckks/minimal_pipeline_test.go) · [Isolated workers](../../experiments/ckks/minimal_pipeline_campaign_test.go) · [Acceptance](../../experiments/ckks/minimal_pipeline_acceptance_test.go)

The prepared suffix uses the pinned encoder/evaluator operations with
a narrower constructor. Its declared dependencies reflect the encoded
DFT factors and their actual BSGS widths, conjugation, repacking, the
projection and EvalMod relinearization. The small regression checks
the suffix's native key lookups and bitwise stage agreement with
stock at identical inputs and keys. It also checks unsupported
key-shape and missing-key failures. Both arms warm the same underlying
native evaluator for the shared stages. The issuer streams each return
row into its full-prefix sum, writes only that sum to disk and keeps
the original constituents private. No stock bootstrapping constructor
runs in a timed worker. [Suffix and comparison test](../../experiments/ckks/minimal_suffix_test.go) · [Issuer and manifest](../../experiments/ckks/minimal_pipeline_keys_test.go)

## Full-prefix key storage restriction

At the fixed $P$ and sufficient cap $\lfloor P/4\rfloor$, only Q indices
0 through 6 can appear in a group with two primes. The product of the
three smallest Q primes exceeds the cap. Thus there are at most three
pairs and at least 14 groups in a cap-valid partition. Both measured
partitions attain that bound. The cap is a screening premise of this
construction, and this count applies within that premise.

Each native full one-P Galois key occupies 153 MiB of coefficient
payload. Each exact 14-row two-P Trace key occupies 133 MiB. One
of the seven Galois elements, 15873, also serves sparse CtS repacking
at level 14 and the first StC factor at level 6. These consumers
require the one-P realization. The grouping policy replaces six
Trace-only native keys and introduces seven grouped keys.
The change in Galois payload is therefore $7\cdot133-6\cdot153=13$
MiB. The two-P return adds another 0.5 MiB. As long as all keys retain
the frozen full prefixes and both representations remain in use
for element 15873, a screened layout cannot reduce loaded coefficient
payload below the native control. This restriction holds independently
of measured latency and observed RSS. Consumer-specific key width
and using the retained native key at this step are distinct
interventions. [Exact manifests and diagnostic observations](../../benchmarks/batch-015-pipeline-build-overlap-m1-max.json)

Source counting gives 359 limb transforms for one native switch
and 304 for one grouped switch in these fixed Trace paths. The native
path applies 17 input inverse transforms, 17×18 digit transforms and
2×18 lowering transforms. The grouped path has 17 input inverse
transforms, 14×19−17 digit transforms and 2×19 lowering transforms.
It uses 266 instead of 306 limb products per output component.
These are static counts for this comparator, including home-digit
NTT reuse and each path's lowering. They do not assign time savings
to one kernel change. [Native sequence](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) · [Grouped schedule](../../experiments/ckks/grouped_prefix_test.go)

## Integer lowering and correspondence

For coefficient-lifted accumulator $(u_0,u_1)$ and secret $s$ suppose
$u_0+u_1s\equiv Pv+e\pmod{PQ}$, and each component remainder
$\rho_i$ agrees with $u_i$ modulo $P$. Lean proves exact divisibility
of every coefficient of $e-\rho_0-\rho_1s$ by $P$. It also proves
that the lowered phase agrees with $v+(e-\rho_0-\rho_1s)/P$ modulo
$Q$. Products use the sign on negacyclic wrap explicitly in the
statement. The executable degree-two example exercises nonzero
wrapped products, a negative divisible error numerator, and a phase
difference that is a nonzero multiple of $PQ$.
[Statement and premises](../batches/015-sparse-return-lowering-spec.md) · [Lean proof](../../Mollu/SparseReturnLowering.lean) · [Executable witness](../../experiments/ReferenceSparseReturnLowering.lean)

| Connection | Evidence |
| --- | --- |
| Integer remainder divisibility and exact retained phase | Machine-checked integer coefficient theorem |
| Fixed-prefix row summation | Distributivity and independent same-row encrypted equality checks from Batch 014 |
| Selection of signed centered representatives in the backend | Boundary regression fixtures and independent integer CRT oracle |
| Runtime QP arrays, key payloads and phase hypothesis | Dimension, serialization and manifest gates plus sampled exact encrypted checks |
| Prepared suffix and stock computation | Same-key small encrypted stage-by-stage equality and actual key-query checks |
| Two real cycles and usable output precision | Chained encrypted execution and finite complex output comparisons |

The mapping from every runtime RNS array to the proof premises remains
an end-to-end refinement obligation. A uniform complex error bound
would also require incoming encoding, switch, rescale and EvalMod
domain control and the projection amplification. The certified
catalog remains empty. [Batch 014 representative tests](sparse-return-deployment.md)

## Joint security and prior art

Within an arm and draw, let $s$ and $t$ be the dense and sparse
fixed-weight ternary secrets with weights 16384 and 32. Both remain
the same through both cycles. The low row encrypts $P_0s$ under $t$
on $q_0P_0$. The published aggregate encrypts $Pt$ under $s$ at its
own full basis. Before summation its row errors are independent draws
from the pinned truncated discrete Gaussian with sigma 3.2 and bound
19.2 and its masks are uniform. The sum retains a uniform mask and
has summed row errors. The native sum contains 17 error draws,
the two-P sum 14. Only aggregates are loaded or exposed to each
worker. For each basis and group, a rotation with element $g$
encrypts $P g_j s$ under $\sigma_g^{-1}(s)$ for group idempotent
$g_j$. The shared one-P relinearization key encrypts $P_0 g_j s^2$
under $s$. The worker manifests give the exact bases, prefixes,
realized hashes, representations and consuming operations. The
experiment's trusted issuer can see both arm exposures and ordinary
fresh encryptions under the same dense key.

The exact base log2 sizes are approximately 96.000002 for $q_0P_0$,
838.000266 for $QP_0$, and 857.585230 for $QP_0P_1$. The pinned
Prune screening adapter was invoked on those three realized
target distributions and rejects fixed Hamming weights. Its
lattice-estimator revision is
`67e4e7d7f658b572128c22698a0fb6226e1e8358`. Sage is absent from
Mollu's shell PATH. An independently configured Prune Sage process
used that checkout for a separate dense-only task. The Prune driver
also rejects a nonzero ephemeral weight, so a suitable fixed-weight
model for these ordinary cases remains an open setup task. A
numerical LWE screen alone would leave the return's
aggregate error law and the related $s$ and $t$ bridge cycle,
relinearization and multi-basis Galois exposures open. Results are
a sampled deployment comparison with different released
transcripts. Concrete and joint security remain unresolved.
[Prune pinned screen](https://github.com/RandomAccessMachines/prune-fhe/blob/0459df852a094d827ea2e63e2bbabb1211dd5552/tools/lwe-screen.py) · [Background inventory](../literature/bridge-and-decomposition.md)

Credit Bossuat et al. for sparse-secret encapsulation, Poulpy for
the width-restricted single-row sparse return in its own
representation, and KLSS for arbitrary unequal RNS partitioning.
Hwang, Seo and Song's level-aware framework is relevant to any
future key-width intervention. The reusable Batch 015 contributions
are a minimal prepared adapter, an exact integer correspondence
lemma, complete encrypted execution evidence, diagnostic timing and
a full-prefix storage restriction.
The stock KLSS reproduction uses its own parameters.
[Sparse encapsulation](https://eprint.iacr.org/2022/024) · [Poulpy](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation) · [KLSS](https://eprint.iacr.org/2023/413) · [Level-aware switching](https://eprint.iacr.org/2023/1328)
