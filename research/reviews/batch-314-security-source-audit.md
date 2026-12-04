# Batch 314 independent security source audit

B313 establishes an eligible CPU and framed-byte comparison of two qualified
N4096 classifier profiles. Its full request moduli lie above the published
106-bit Category-128 ordinary-LWE comparator for that dimension. The CI
comparison to the table is indicative only. Standard BGV at N8192 can retain
its exact Q and plaintext field. CI at N16384 must replace all five H47 Q
limbs before native qualification. Matched security remains open.

## Realized transcript

I inspected [the compiled B313 driver](../../experiments/quantized/two_stage_b313_live_square_client_test.go),
[the common input path](../../experiments/quantized/two_stage_columns_test.go),
[the symmetric codec bindings](../../experiments/quantized/two_stage_b242_fresh_client_test.go)
and [the campaign](../../benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/campaign.json),
compiled at `f6db6d68a1747d3ba73bf4fe690b1725c89bb4d6` with receipt SHA-256
`696c275203609f39712272bc3be5a3a1ae287a57d6936ff0e38ab0a82ac7aac0`.
Each client independently generates a secret and sends 64 degree-one symmetric
ciphertexts at full Q, one ciphertext per feature. Each ciphertext packs 4,096
queries. A fresh secret is used for each warmup and each timed request, 48
secrets across the two arms. The runner compares secret digests locally and
serializes distinctness attestations. It issues no public encryption key,
evaluation keys or P-basis material. The three tight frames contain the
request, ten degree-four scores and one degree-eight square. The reply is
deterministic public postprocessing of the request. Its use of powers of the
same secret during trusted decryption adds no independent samples or
key-dependent plaintext encryption to this ciphertext-only transcript.

| Full request exposure | Standard BGV | Conjugate-invariant CKKS H47 |
|---|---|---|
| Native secret dimension | 4096 | 4096 |
| Ordered Q | `1125899906826241,194723964682241,33538049,33292289` | `288230376150876161,557057,709314416096919553,17592185438209,17592186028033` |
| log₂(Q), using the exact product | 147.456403936 | 224.386668262 |
| Live score and square frames | Q0 and Q1 | Q1 and Q2 |
| Message convention | T = 147457, centered T polynomial times T⁻¹ mod Q | Real slot encoding at input scale 2⁴⁷, computed score and square scales near 2⁵⁶ and 2¹¹² |

The received symmetric sample in either ring has `c0 = M − a*s + e` and
`c1 = a`. The BGV `T⁻¹` is part of the public message embedding. The fresh
encryption error uses the same sampler as CI, so its scalar estimate uses
the noise drawn by the encryptor. T is neither an exposed ciphertext limb
nor a multiplier on this error. The public CI scale enters the message
encoding and the accuracy contract. The recorded settings are probability-
mode ternary with nominal nonzero rate 2/3, and Gaussian with nominal
σ = 3.2, cutoff 19.2 before rounding and integer support [−19,19]. The
ternary sampler has a finite probability table and no fixed Hamming weight.
The Gaussian sampler rounds its accepted variates. Each small integer
coefficient is shared across the CRT limbs. Uniform masks are sampled by
rejection in each Q limb, with public invertible NTT and CRT representations.
[Pinned native encryption](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/encryptor.go#L347-L435) ·
[Default parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/security.go#L5-L19) ·
[Ternary sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_ternary.go#L24-L43) ·
[Gaussian sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go#L151-L175)

## Which scalar screens apply

For public admissible input, subtract the corresponding encoded message. In
the standard ring `Z[X]/(X^N+1)`, the constant coefficient of `a*s` is
`a[0]*s[0] − Σ(i=1…N−1) a[N−i]*s[i]`. The signed permutation preserves the
uniform scalar mask law. CI is the maximal real subfield of conductor `4N`,
with rank `N` in the basis `1, b_i = X^i + X^(−i)` in the ambient ring
`Z[X]/(X^(2N)+1)`. Since `b_i*b_j = b_(i+j) + b_(i−j)`, its constant
coefficient is 2 on matched nonconstant indices and 0 on unmatched ones.
The constant row thus has mask `(a[0], 2*a[1], …, 2*a[N−1])` against the
actual coefficient secret. Multiplication by 2 is invertible at odd Q. In
both cases the row keeps the one original constant coefficient of the error.
The CI ambient embedding has reflected coefficients determined by the N
stored coefficients. Its ambient rank does not supply another N unknowns.
[Kim and Song, §§3.1–3.2 and (2)](https://eprint.iacr.org/2018/952.pdf#page=7) ·
[Lattigo CI NTT](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ntt.go#L739-L785)

Thus `m=64` models the one-row-per-mask projection with the actual
independent-mask structure, subject to the modeled sampler. It discards
information, so an estimate on that projection cannot bound the whole
transcript. `m=64N` gives a separate ordinary-LWE sensitivity screen when
all the coefficient rows are treated as independently uniform. Rows in the
same multiplication matrix are functions of one mask, in both rings.
The expanded surrogate has no certified relationship to the cost of
attacking the structured input. `m=∞`, if used to compare with a published
reference, is a third model. CRT limbs, evaluate-only replies and different
fresh target secrets do not increase the per-key independent sample count.
A multi-target policy needs a separate analysis.

I inspected the clean existing Lattice Estimator checkout at
`67e4e7d7f658b572128c22698a0fb6226e1e8358`. `LWE.Parameters` accepts
`n,q,Xs,Xe,m`. It has no number-field or correlated-matrix input. Use the
exact full integer Q, native rank N, nominal `ND.Uniform(-1,1)` and
`ND.DiscreteGaussian(3.2)` with the sampler support recorded separately.
The model matches the nominal secret variance `2/3` and treats the
implemented rounded and truncated noise by its nominal scale. The existing
[B241 screen](batch-241-lwe-screen.md) used MATZOV, GSA for primal shapes,
and unrelated Q profiles. Its estimates do not carry over to B313. A new
screen should retain per-attack status and sample assumptions, including
unsupported, timed-out and infeasible searches. Ring-aware comparison also
needs the actual field and native noise geometry. For example, the CI
constant basis element has squared real embedding norm N and each
nonconstant one has norm squared 2N, since the nonconstant terms of
`b_i² = 2 + X^(2i) + X^(−2i)` sum to zero over the embeddings. The native coefficient sampler does
not instantiate an identical canonical error geometry in the two rings.
An any-ring hardness theorem invokes its own assumptions and supplies no
concrete cost for this implemented law.
[Pinned estimator inputs and normalization](https://github.com/malb/lattice-estimator/blob/67e4e7d7f658b572128c22698a0fb6226e1e8358/estimator/lwe_parameters.py#L12-L71) ·
[Peikert–Regev–Stephens-Davidowitz, §§2 and 6](https://web.eecs.umich.edu/~cpeikert/pubs/rlwe-anyring.pdf)

## Parameter and release decision

The [Bossuat et al. ordinary-LWE table, §5.1 Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)
uses σ = 3.19 and nominal ternary ceilings 106, 214 and 430 at dimensions
4096, 8192 and 16384. The original BGV request is inside the 214-bit
comparator at N8192. All four explicit Q primes and T have `q−1 ≡ 0`
modulo 16384, so the required native standard NTT and dense plaintext
splitting are compatible. A generated-prime convention requesting order
32768 is stricter. For the CI chain, even N8192 requires order 32768,
where four limbs fail and the original request is already above 214.
At N16384, the five original `q−1` residues modulo 65536 are
`[16384,32768,16384,49152,49152]`. Exact compatible replacement primes and
the resulting scale cascade, score/reply prefixes and retained square must
be checked anew. A table ceiling supplies a candidate filter. It neither
equates these number fields nor estimates a specific attack cost against
the bound transcript. [Native ring constructors](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/ring.go#L249-L278)

The dimension conclusion is for the retained H47-style chain. A separately
priced CI N8192 chain at or below the 214-bit comparator would need a new
scale and sampled precision qualification. Keeping the strongest feasible
profile on each side avoids interpreting extra parameter headroom as a
scheme cost at a common security target.

The benchmark decrypts and releases inside a trusted client in the same
test process. The evaluator-facing ciphertext-only model excludes raw
decrypted values, error and reject signals, and decoder-side measurements.
The research receipt includes limited decoded witnesses from fixed public
inputs and one-use test keys. Publishing comparable diagnostics in a
deployment would expand the transcript. The tight public frame check binds
layout and parameter metadata. It provides no authentication of ciphertext
contents or proof of honest evaluation. Distinguish private release,
plausible observer access to honest releases and active modified responses.
Approximate decryption exposed to an observer can require a stronger game
even for honestly evaluated ciphertexts. B313’s sampled correct rounding
does not establish that the released rounded value or refusal behavior is
secret-independent on all permitted requests. Neither tested path supplies
active-response integrity or a decryption-feedback guarantee. Any active
deployment claim needs a way to verify the evaluator's response and an
explicit policy for observable failures and released values.
[Frame reader](../../experiments/quantized/two_stage_transport_test.go#L256) ·
[Li and Micciancio, §1, Figure 1 and the IND-CPA^D game](https://eprint.iacr.org/2020/1533.pdf#page=3)

Before a 128-bit research comparison, fix a classical cost and success
policy for both arms and declare who sees the outputs and how many
independent requests use each secret. Bind exact ordered native Q/T/P,
each reply prefix, key and sampler inventories, native scales, occupancy
and actual release behavior. Requalify the retained classifier and
encrypted square on the same 4,096 useful rows, charging unused slots,
key material and any conversions. The next discriminating check is one
native correctness qualification of the standard N8192 BGV seed and the
independently selected N16384 CI replacement on the same held-out inputs.
Store their new exact manifests before any timing. A matched-security
claim also requires justified model applicability and comparable
completed estimates against those manifests. This audit ran Python
3.12.10 on Darwin arm64 to check the bound campaign's exact products,
frame widths, fresh-client ordinals and NTT residues. It did not run
Sage, an attack estimate, a native encryption or a performance test.

## Receipt replay

```sh
python3 -B -S - <<'PY'
import hashlib, json, math
from pathlib import Path

path = Path('benchmarks/batch-313-live-square-client/75e18104-5dbd-4cad-855c-d44b91488cf8/campaign.json')
raw = path.read_bytes()
assert hashlib.sha256(raw).hexdigest() == '696c275203609f39712272bc3be5a3a1ae287a57d6936ff0e38ab0a82ac7aac0'
report = json.loads(raw)
assert report['client_context_count'] == 48 and report['execution_complete']
assert report['compiled_source_revision'] == 'f6db6d68a1747d3ba73bf4fe690b1725c89bb4d6'

def frame(moduli, count, degree):
    return 32 + 4096 * count * (degree + 1) * sum(q.bit_length() for q in moduli) // 8

profiles, contexts = {}, []
for block in report['blocks']:
    assert {a['arm'] for a in block['arms']} == {'A', 'B'}
    for arm in block['arms']:
        q = arm['q']
        assert all(type(prime) is int for prime in q)
        assert not arm['p'] and arm['evaluation_key_bytes'] == 0
        descriptor = q, arm['ring'], arm['score_frame_q'], arm['square_frame_q']
        assert profiles.setdefault(arm['arm'], descriptor) == descriptor
        for row in (arm['warmup'], arm['sample']):
            assert row['client_key_distinct'] and row['query_count'] == 4096
            contexts.append(row['client_ordinal'])
            assert row['request_bytes'] == frame(q, 64, 1)
            assert row['reply_bytes'] == frame(arm['score_frame_q'], 10, 4)
            assert row['square_reply_bytes'] == frame(arm['square_frame_q'], 1, 8)
assert sorted(contexts) == list(range(48))
for name, (q, ring, scores, square) in sorted(profiles.items()):
    order = 16384 if name == 'A' else 65536
    moduli = q + ([147457] if name == 'A' else [])
    print(name, ring, math.prod(q), math.log2(math.prod(q)),
          [(prime - 1) % order for prime in moduli], scores, square)
PY
```
