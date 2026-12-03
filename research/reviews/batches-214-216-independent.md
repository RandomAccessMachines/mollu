# Independent review of Batches 214–216

## B214 prepared receiver

The reviewer reconstructed the selected negacyclic convolution
independently at native source `c9f1ad3`. The maximum unreduced
degree is 518, so reduction enters only positions 0–6 and misses
all coefficients of residue seven modulo eight. The direct
integer reference agreed with all 256 ideal field/channel/feature
targets. Cheetah already uses the reverse block placement in
its fully connected protocol. This test uses two encrypted
operands, a P-scaled gain and a degree-two reduction after the
weighted product. [Cheetah §3.1, equations 4–5](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf) ·
[Frozen native contract](../batches/214-delayed-coefficient-fold-spec.md)

The native tensor multiplies phase by `t`. QP values are
issued with the canonical `t⁻¹` signal. The gain and mean
are scaled by `P` before encryption. The realized relin
key belongs to the same secret on both limbs. The test
checks every component quotient against the corresponding
centered residue and modular inverse, and pays a separate
relin residual. The receipt binds the actual fixture and
executing Go source. It includes six fresh keys, twelve
evaluations and 768 selected values that agree both before
and after relin, with 18,432 exact quotient checks and twelve
midpoint positions. The reviewer replayed the exact archive,
inspected the native source and checked the native receipt.
[Native source](../../experiments/quantized/stories_b214_delayed_coefficient_fold_test.go) ·
[Native receipt](../../benchmarks/batch-214-native-delayed-coefficient-fold.json)

The last residual includes `ρ₂s²` and the earlier gain
error still contributes through `DE+tEη_D`. The synthetic
zero-prephase example reaches a local error of −2. The
two-unit inherited gain witness still wraps. A separate
toy witness rejects replacing native QP issuance with a
component-centered Q-only lift. The actual feature-35
high channel at field 50,177 allows a value-error vector
`−10 sign(J_h)` that produces decoder argument
−48,475,727,174 and residue 46,290 instead of 21,641.
Even a final pure remainder correction of up to 528
coefficient units leaves that wrap quotient unchanged.
This is an allowed support witness and supplies no event
probability. [Exact receipt](../../benchmarks/batch-214-delayed-coefficient-fold.json)

Lean proves the selected coefficient and division identities
under the stated phase and centered representative conditions.
The Go checks sample actual NTT, key and codec correspondence.
Publishing a ciphertext for all coefficients to a holder of
the secret would also disclose the unselected terms. A
restricted release must pay for masking or extraction and
the actual encrypted successor. The experiment provides no
joint security claim at its arithmetic-fixture ring size.
[Fold theorem](../../Mollu/CoefficientHeadFold.lean) ·
[Lowering theorem](../../Mollu/SparseReturnLowering.lean)

The follow-up source `3a710af` compares the two orders using
identical realized high inputs and the same low relin key on
each pair. The review verifies actual binary, executing source
and fixture digests, six distinct value and relin identities,
and the independent archive targets for all 1,308 pre/post
early wrong-residue records. Their carry quotients range from
−8 to 9. Early is wrong at 654 of 768 selected positions at
each stage. Late has zero observed wrong residues. Early uses
one active tensor limb and late uses two. Across both channels
each arm lowers six components. These constraints matter for
the precision comparison and do not support a latency ranking.
[Frozen comparison](../batches/214-early-late-attribution-spec.md) ·
[Paired native receipt](../../benchmarks/batch-214-native-attribution.json)

## B215 shared square

The realized correction is a fixed function of `c₁²`. Native
constant addition changes only the body. Reconstructing the
two components at the squared scale with the actual codec
word recovers the stock pre-rescale ciphertext. All four
`k_i²` exceed 64 bits and the implementation uses big integers.
The proof requires no linearity of the correction. The native
differential checks the exact codec, scale and unchanged later
stages. [Lean theorem](../../Mollu/ShiftedSquare.lean) ·
[Native source](../../experiments/quantized/stories_b215_common_rms_square_test.go)

Independent review rejected the first receipt's post-correction
fingerprints because the observer reused the pre-correction
receivers. The upper products had used the correct factors.
Commit `535ad934660a7bfbf4174cbc294ac499eca1412d` repairs the
observer and repeats the test with the same donor inputs and
bank. All 16 corrected fingerprints agree pairwise and change
from their rescale fingerprints. Other outputs agree across
both attempts. The verifier now rejects the stale digest even
if both compared arms report it. [Rejected receipt](../../benchmarks/batch-215-common-rms-square-observation-rejected.json) ·
[Corrected receipt](../../benchmarks/batch-215-common-rms-square-raw.json)

The reviewer checked the exact source hashes, corrected binary
hash, original draw-zero manifest and 60 inverse comparison
records across three masked packets and a transparent wrap
case. Fifteen successor checkpoints agree with B210. The
maximum complex final error is `0.0004920523301554048` under
the unchanged `2e-3` release gate. Seven relinearized products
become four with seven rescales in both arms. The 207,618,048 B
figure counts omitted active coefficient visits at Q10. The
actual resident bank is unchanged, and the experiment measures
neither latency nor memory traffic. The replay ran on CPython
3.12.10. The corrected native test ran on ARM64 macOS with
Go 1.25.2 and Lattigo 6.2.0. [Replay](../../benchmarks/batch-215-common-rms-square-replay.json) ·
[Reproduction](../batches/215-common-rms-square.md#reproduction)

## B216 query factors

An independent rational exponential enclosure reconstructed
the chart words from the pinned F40 fixture. Direct signed
ambient convolution with a centered inverse Vandermonde
confirmed all six clean shapes in both fields and channels.
At eight queries, field 50,177 and high-channel feature four,
the exact ambient coefficient 39 starts at −4,019,577,457.
A signed unit vector of support 64 adds −40,099,551,674.
All eight residues of that feature change after the carry.
The first changes from 20,089 to 44,738. [Exact receipt](../../benchmarks/batch-216-query-crt-head-fold.json)

An independent radius-two stress on size four, field 50,177,
high channel, rows 4–7 and feature zero moves coefficient
seven from 751,919,064 to 44,726,640,448. It changes the first
field response from 34,788 to 10,139. For each witness, a gain
term at ambient index `i` with value `a_i` assigns the value
error at `(target−i) mod N` the desired sign times `sign(a_i)`,
flipped when `i>target`. This yields the exact endpoint and
allows the full faulty polynomial to be reconstructed. A
different primitive root merely permutes and signs the
subring coefficients and preserves the bound for a fixed
query grouping.

Four is the largest passing catalog size under the nominal
value-only unit box with ideal gain and final operations. Each
full packet shape spends 65,536 coefficient positions per
tensor limb across the calls before transforms. Native batching,
throughput, selective disclosure and joint security remain
open. No encrypted timings were needed for this rejection.
[Exact replay](../batches/216-query-crt-head-fold.md) ·
[NeuJeans §3.2](https://arxiv.org/pdf/2312.04356#page=7)

The stand-alone checker reads the pinned inputs, performs
direct modular elimination and matches the unit witness's
error-vector digest. It reconstructs both selected failures.
[Independent checker](../../experiments/independent_query_crt_witness.py)

```sh
python3.12 -B experiments/independent_query_crt_witness.py
```
