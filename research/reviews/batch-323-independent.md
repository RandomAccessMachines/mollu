# Batch 323 independent review

Close the frozen feature anchor at the tested integer units. More
strongly, the retained F22 residual cannot satisfy the existing
normalized fitted-output gate on two held-out queries under any
common scalar inverse and the fixed feature weights. This holds even
with perfect recovery of the ciphertext words. Moving the energy
channels, changing their CRT representation or choosing a different
scalar approximation cannot address that residual-direction error in
this interface. Returning more precise residuals or using a
feature-dependent correction remains open. [Frozen anchor study](../batches/323-anchored-energy-spec.md)

## Range and complete comparison boundary

Starting from `5e7f67954a5c2a10752ecfe67f96fa7c2c1d2b38`, I rebuilt
all 2,048 F22 residual words using nearest-even rounding of exact
rational dyadics from the pinned B219 inputs. The first-eight
feature means give the exact anchor energy 39,945,398,323,438.
On held rows 8–31, the direct F44 energy needs 142,368,408,103,648
interval codes. The linear channel needs 177,177,005,215,077,
or 88,588,502,607,539 after exact division by two. The quadratic
channel needs 157,180,421,822,278 with difference gcd one. This
independently agrees with the discovery receipt. A different pilot
anchor from the single disjoint B170 warmup `[490,505]` also enlarges
quadratic width to 394,342,173,174,329 on all 32 queries. Held rows
`[309,489]` and `[382,86]` have opposite residual-sum parity.
For any integer anchor `a`, `H(x)=Σ(xᵢ−aᵢ)²` is congruent modulo two
to `Σ(xᵢ−aᵢ)`. This excludes an exact shared even divisor of the
quadratic differences between these rows. The observed gcd-one
claim concerns the tested anchors. [Discovery receipt](../../benchmarks/batch-323-anchored-energy.json) ·
[B170 fixture](../../benchmarks/batch-170-residual-rms-fixture.json)

All 32 pairs of energy addends can fit one full BGV reply if the
duplicated residual supplies complementary row lanes. The favorable
schedule `(m_H·d)²+(m_L·2a)·d` uses the existing square and two
additional public diagonal applications, one fused with the linear
feature weights. A shared fold requires compatible active basis and
message tag. A row exchange and an add can recombine the channels.
A same-unit recombination then has the original energy span.
Public centering or signed lifts change the representatives and
leave the spans. A CRT pair can widen recoverable capacity, pays both
field objects in the tested geometry and still cannot address the
scalar obstruction. Rounding to two mixed precision channels is a
different operation. In an ideal clear diagnostic, separately
rounding both F44 addends to steps of `2^32` or `2^34` passes the
prepared chart gate. It still misses the fitted normalized gate.
Neither diagnostic implements a homomorphic rounded quotient.
[B266 row geometry](../batches/266-bgv-row-pair.md) ·
[Independent arithmetic receipt](../../benchmarks/batch-323-rms-scalar.json)

B265's stronger eligible arm B measured 14.192 ms and 1,706,258
serialized bytes, with shared realized key material charged
separately. Its timer ends after delivering the residual and
energy frames, before any RMS inverse. The common tight coefficient
forecast is 1,439,744 B. The same N8192 ordinary BGV variance-only
screen with both channels in one frame and exact `L/2` still has
the original B266 optimistic 1,437,696 B cost. This 2,048-byte margin
contains no measured advantage of anchoring and no charged nonlinear
continuation. At N4096 the analogous 1,165,312 B already exceeds
B263's 1,162,240 B tight forecast. The closest priced B266
configurations fail its clean late-drop check. Those failures refer
to the B266 bases. The B323 split adds public weights and needs its
own phase analysis on any changed basis. [Eligible CKKS transport](../batches/265-paired-transport.md) ·
[Compact CKKS control](../batches/263-sharded-ckks-rms.md) ·
[Fixed-chart refusal](../batches/266-bgv-row-pair.md)

## Exact two-feature continuation refusal

The normalized-output check uses the B275 fitted reference, which
is stronger than the B265 transport gate. The fixed reference target
for feature `f` is `t_f = γ_f p_f P15(e)`. Here `p_f` is the exact
F46 prepared residual before B266 quantization, `γ_f` is the
published B170 weight, and `e` is the F46 chart used by the B170
degree-15 polynomial. The independently evaluated Chebyshev recurrence
treats the published binary64 coefficients and gamma as exact dyadic
numbers. If the evaluator returns `γ_f (x_f / 2^22) g` with one
real gain `g` per query, each feature requires
`|b_f g − t_f| ≤ 1/2000` with `b_f = γ_f x_f / 2^22`.
A complex scalar offers the same necessary bands for its real part.
[B275 output contract](../batches/275-rms-reference-join-spec.md) ·
[Exact check](../../experiments/replay_b323_rms_scalar.py)

| Held query | Feature forcing lower gain | Feature forcing upper gain | Outward bound on best possible pair error |
| --- | ---: | ---: | ---: |
| `[309,489]` | 19 requires at least 4.274535171570 | 53 requires at most 4.264195083986 | at least 0.000540746160 |
| `[161,261]` | 5 requires at least 4.063429359728 | 31 requires at most 4.062259723860 | at least 0.000631298366 |

For two features the lower bound follows from
`|b_j t_i − b_i t_j| / (|b_i|+|b_j|)`, since the common gain
cancels and the two residual errors are each at most the larger
one. The standalone theorem `B323Witness.no_common_gain` proves
the first contradiction for exact slopes and both closed target
enclosures. The Python replay explicitly checks that the realized
prepared targets lie in those enclosures and that the slopes equal
the stated rationals. The Lean witness does not evaluate the archived
model or verify the Go backend. [Lean witness](../../experiments/ReferenceStoriesRmsScalar.lean) ·
[Full rational endpoints](../../benchmarks/batch-323-rms-scalar.json)

| Lossless reconstructed input | Ideal held fitted error, upper endpoint | Scope |
| --- | ---: | --- |
| F10 gain and F12 difference | 0.000682945768 | Two impossible common-scalar row pairs |
| F11 gain and F12 difference | 0.000529670433 | Ideal inverse fails with the tested quantizer. A different common scalar is not excluded by band intersection. |
| F10 gain and F13 difference | 0.000606019898 | One impossible common-scalar row pair |
| F11 gain and F13 difference | 0.000255002680 | Ideal inverse fits the held fitted and model gates |

The ideal inverse is enclosed with exact 128-bit dyadic endpoints.
Its model-component error stays below `2e-3` for all four controls.
The F24 control has 2,514,829,354,878,169 quadratic interval codes.
Even granting exact linear division, one-frame row multiplexing and
the old variance-only screen, the single-field F24 floor is
1,552,384 tight coefficient bytes at N8192. A two-field CRT floor
is larger under the same shared-basis frame model. The F24 point
therefore passes the ideal numerical test and misses this particular
representation's price screen. It qualifies no actual cryptographic
precision or parameter security. A later exact experiment may grant
a separately priced energy quantizer alongside the more precise
residual, with both retained encrypted outputs and the same fitted
gate. It owes the actual additional requests, field work, nonlinear
join and phase budgets.

I ran the exact independent replay on Darwin ARM64 with Python
3.12.12. The work used published fixtures, no native encrypted rerun,
and no timing or security estimation. The separate Lean author
checked the literal witness at `a1f61607e0bf351ba02c3ec2cc58b124919883f5`.
I inspected that statement against the exact target enclosures.

```sh
python3.12 -B -S -m experiments.replay_b323_rms_scalar --verify
```
