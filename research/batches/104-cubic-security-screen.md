# Batch 104 concrete parameter screen for the cubic lookup

Frozen on 2026-12-03 KST at `1b6d2f2` before the executable
screen. Determine whether the degree-1,024 cubic result can
enter a 128-bit cost comparison, and identify a closer profile
that can be tested within the existing raw key budget.
[Measured lookup profile](097-interleaved-cubic-lookup.md) · [Projected precision gate](099-cubic-joint-noise.md)

The scope is the actual short ciphertext, the blind rotation
key issued by the pinned backend, and the extracted coefficient
samples. Model the two- and three-digit keys as separate releases.
The proposed hybrid still needs a joint game for the additional
CKKS and conversion keys. Keep output accuracy, the public secret
distribution, modeled security and measured CPU separate.

## Frozen checks

- Read the exact pinned parameter and sampler code. Record the
  source and target distributions, mask and phase equations,
  modulus, raw gadget scales, key row counts, and the serialized
  Fourier representation.
- Compare the short source law to the block-binary parameters
  published by Lee et al. Use the Security Guidelines Table 5.3
  uniform-binary row as a reference for the accumulator. Treat
  the mixed block-prefix law and joint gadget messages as
  separate estimator inputs and record unsupported cases.
- Reproduce the measured key sizes and the rule of four cubic
  outputs for each head. Compare degree 2,048 with two aligned
  coefficients per rotation and rank two at degree 1,024. Price
  the same folded address count, both gadget depths, extraction
  dimensions, and the remaining level-14 conversion budget.
  Compare against the Batch 095 word-count model separately
  from the measured result in Batch 097.
- Screen increasing the short noise to `2^-15` and increasing
  the degree-2,048 accumulator noise to `2^-50`, normalized by
  the native torus modulus. Also check the degree-1,024 rank-one
  case at normalized noise `2^-23`. Record the backend's
  blind-rotation variance heuristic over gadget base bits 2–18
  at both depths, subject to the native gadget width constraint.
  This predicts neither a probability of passing the feature
  gate nor a concrete security level.

The measured degree-1,024 profile cannot enter the normalized
comparison if its accumulator misses the reference screen or if
the actual distribution and joint exposure remain unsupported.
Advance a proposed retune only as an arithmetic experiment if
its budget leaves room for a charged return. Paired encrypted
precision, the return itself, and security equivalence require
separate evidence.
[Block-binary parameters, §§3.1–3.2](https://eprint.iacr.org/2023/958.pdf#page=7) · [Security Guidelines, Table 5.3](https://cic.iacr.org/p/1/4/26/pdf#page=13)

After reproducing the stock geometry, add the published
short dimension 630 with block length two at the same
two-lane degree 2,048 and normalized errors `2^-15` and
`2^-50`. Price it with two base-`2^15` digits and three
base-`2^11` digits. The base sweep uses only the pinned
variance model. The separate Batch 106 freezes the
encrypted holdout and gate before testing this profile.
[Lee et al., Table 1](https://eprint.iacr.org/2023/958.pdf#page=9) · [Encrypted stress-test protocol](106-raised-cubic-parameters.md)

## Realized key exposure

Batch 097 inherits the `ParamsUint4` dimension 820, block
length four and Gaussian scales. It issues rank-one keys at
degrees 1,024 and 4,096, with two base-`2^15` or three
base-`2^12` gadget digits. The stock parameter set instead
uses degree 2,048, one base-`2^22` digit and the opposite
default bootstrap order. The experiment selects the order
whose input is a short key and publishes the blind-rotation
bank. It retains the extracted large-key samples. The stock
bootstrap key-switch bank has no consumer here. The pinned
package's published estimates cover its stock parameter set
with `BDGL16` costs. Changes to the degree, provisions or
sampling require a fresh assessment.
[Backend parameter literal](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/params_list.go#L132-L158) · [Backend security notes](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/SECURITY.md) · [Experiment source](../../experiments/quantized/stories_interleaved_cubic_test.go)

With `q = 2^64`, each stock short block is drawn uniformly
from zero and the four standard unit vectors, independently
across 205 blocks. The marginal mean is `1/5`, variance
`4/25` and same-block covariance `−1/25`. The support has
`5^205` elements. In `NewSecretKey` the short key aliases the
first 820 entries of the flattened GLWE secret, with IID
uniform-binary coefficients in the tail. In the paired case
the experiment copies the short prefix between degrees,
updates its FFT secret and samples the tails independently.
For Batch 106 the corresponding law has 315 independent
blocks of length two with three states each. Expected short
weight rises from 164 to 210, and the public mean compensation
changes from `1/5` to `1/3`. Neither prefix has the IID
binary law of the reference table.
[Secret layout](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor_key.go#L10-L47) · [Sampler](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/encryptor.go#L137-L151)

The short LWE phase is `b + ⟨a,s⟩` modulo `q`. Each GLWE
row uses an ideal coefficient-ring phase `b + Σ aᵢSᵢ` over
`(Z/qZ)[X]/(X^N+1)`. Masks are sampled afresh and uniformly
before Fourier conversion. The sampler rounds a floating
Gaussian draw with nominal standard deviations `qα` and
`qβ` in the two spaces. The measured normalized values are
`α ≈ 2^-18.6` and `β ≈ 2^-52`, giving nominal GLWE standard
deviation 4,096 torus words. In gadget row `t`, starting at
zero, the intended payload is `sᵢ hₜ` in the constant diagonal
row and `sᵢSⱼ hₜ` in the other rows, where
`hₜ = 2^(64−b(t+1))` and `b` is the gadget base bit count.
The published representation consists of binary64 Fourier
arrays. Actual GLWE issuance also uses short-secret FFT
multiplication. The ideal coefficient-phase account leaves
its rounding audit and exact interpretation of the serialized
samples open. At the tested payloads, there are 3,280 separate
masked GLWE ciphertext rows for two digits and 4,920 for
three, all under the related target key. The records contain
profile data and sizes. The release analyzed here is the
bank the server would need.
[LWE phase](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/lwe_enc.go#L33-L47) · [GLWE sampling](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/glwe_enc.go#L36-L42) · [Bank generation](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap_keygen.go#L40-L84) · [Fourier serialization](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap_key_marshal.go)

For ideal coefficient rows, reducing the first gadget digit
modulo `2^49` for base `2^15`, or `2^52` for base `2^12`,
annihilates its payload and keeps the same rounded error law
modulo that smaller modulus. This is only an ideal projection.
The screen does not assume exact inversion of the stored
Fourier arrays, independent negacyclic samples from one row,
or security of the self-related gadget messages. A deployment
that combines alternative banks sharing a short prefix or
adds ingress and return keys needs a joint transcript analysis.

## Security and arithmetic screen

The rank-one degree-1,024 bank misses the Guidelines
independent uniform-binary 64-bit reference by 28.3 bits of
GLWE **noise width**. At dimension 2,048, the same stock
noise misses by 1.7 bits. Increasing the normalized GLWE
noise to `2^-50` at dimension 2,048 places the noise width
0.3 bits above that reference. These margins concern the
table's noise inputs. The table gives neither attack-cost
bits for the measured profile nor a guarantee for its
combined block/binary target and related-key bank. The
degree-4,096 arm exceeds the independent-law noise reference,
with less favorable memory and precision. For the packed CKKS
control, the maximum published QP geometry is about 783.41
bits at degree 32,768. The table's corresponding IID
uniform-ternary reference lists 868 bits with Gaussian width
3.19. The control's realized secret and gadget transcript
still need their own assessment. The measured lookup cannot
be ranked against it at equal security.
[Security Guidelines, Tables 5.2–5.3](https://cic.iacr.org/p/1/4/26/pdf#page=12) · [Packed control receipt](../../benchmarks/batch-095-factored-gap-control.json)

Lee et al.'s published block-binary setting at dimension 630,
block length two and normalized LWE noise `2^-15` reports
128.8-bit estimator and modified-estimator costs and
139.793-bit hybrid MITM cost. Their GLWE target settings
have different dimension and noise. Their block-length-four
profile at dimension 788 reports 127.4 modified-estimator
bits with `α = 2^-15`. Those rows motivate retuning the
short source. The original source dimensions and noise,
and the changed blind-rotation target, preclude transplanting
either estimate directly. The candidate short noise is
0.0625 of a coarse-address step before rounding, compared
with about 0.00515 for the original setting. Address and
table-output errors remain experimental gates.
[Block-binary attack models, §§3.1–3.2 and Table 1](https://eprint.iacr.org/2023/958.pdf#page=9)

The raw bounds below charge the complete Fourier bank at
eight bytes per word. Serialized bank bytes add the fixed
40-byte header. The 231 MiB budget is the gross difference
from the existing CKKS key geometry at the modeled lower
prefixes. It must cover all added bridge materials. The
modeled eight-head word counts charge the same four cubic
coefficients per head. They compare different arithmetic
kernels and exclude input conversion, return, and ordinary
CKKS cubic evaluation after the lookup.

| Geometry and short key | Digits | Rotations per head | Bank MiB | Raw bridge budget MiB | Eight-head gadget words | Heuristic normalized rotation σ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Larger measured-noise bank, N=4,096, rank 1, n=820 | 2 | 1 | 205 | 26 | 214,958,080 | `5.04e-7` |
| Direct measured-noise bank, N=1,024, rank 1, n=820 | 2 | 4 | 51.25 | 179.75 | 214,958,080 | `1.19e-7` |
| Paired, N=2,048, rank 1, n=820 | 2 | 2 | 102.5 | 128.5 | 214,958,080 | `2.55e-7` |
| Direct, N=1,024, rank 2, n=820 | 2 | 4 | 115.3125 | 115.6875 | 483,655,680 | `2.31e-7` |
| Paired, N=2,048, rank 1, n=630 | 2 | 2 | 78.75 | 152.25 | 165,150,720 | `2.65e-7` |
| Paired, N=2,048, rank 1, n=630 | 3 | 2 | 118.125 | 112.875 | 247,726,080 | `2.61e-8` |
| Packed CKKS control | — | — | — | — | 247,595,008 | — |

The two-digit `n=630` arm accounts for 66.7% of the packed
CKKS control's gadget word proxy at the lookup stage. Its
smallest prospective lane limit is only about `1.16σ` in
the backend's standard-deviation model. Three base-`2^11`
digits move the same limit to `11.75σ` with a word count
already 0.05% above the packed control before bridges. The
heuristic sums decomposition, GLWE encryption and FFT terms.
It predicts neither a measured tail nor joint output accuracy.
With degree 1,024 and rank one, raising the noise instead to
`2^-23` clears the table's noise comparison yet the best
three-digit standard deviation in the base sweep is about
`0.00436`. The smallest prospective lane cap is `3.07e-7`
in those units. Lower rounding error or a different gadget
could only be evaluated under the resulting precision and
transcript constraints.
[Backend variance model](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/params.go#L662-L681) · [Paid return screen](103-paid-return-screen.md) · [Executable receipt](../../benchmarks/batch-104-cubic-security-screen.json)

## Pinned estimator check and decision

On macOS ARM64, Sage 10.8 with Python 3.12.16 and SciPy
1.16.3 finished all seven single-thread queries at the pinned
`lattice-estimator` revision. Each query uses `primal_usvp`,
`RC.MATZOV` and `gsa`. These are conditional ordinary-LWE
proxies with IID uniform-binary coefficients and independent
scalar masks. Nominal error width is supplied to a discrete
Gaussian model. The GLWE proxies admit one independent
scalar slice per encrypted row with fictitiously known,
removed payloads. The ideal projection query instead uses
the projected first-digit rows. They model no extra samples
from the polynomial coefficients or bridges.
[Pinned estimator revision](https://github.com/malb/lattice-estimator/tree/67e4e7d7f658b572128c22698a0fb6226e1e8358) · [Query inputs and raw results](../../benchmarks/batch-104-cubic-security-screen.json)

| Proxy | Dimension | q bits | Nominal σ words | Scalar rows | `log₂(rop)` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Measured short width | 820 | 64 | `4.64e13` | Unlimited | 133.323 |
| Retuned short width | 820 | 64 | `2^49` | Unlimited | 161.997 |
| Short `n=630` trial | 630 | 64 | `2^49` | Unlimited | 124.486 |
| Measured direct, ideal known messages | 1,024 | 64 | 4,096 | 3,280 | 63.932 |
| Measured direct, ideal first-digit projection | 1,024 | 49 | 4,096 | 1,640 | 87.215 |
| Degree 2,048 with measured noise, ideal known messages | 2,048 | 64 | 4,096 | 3,280 | 126.121 |
| Degree 2,048 with increased noise, ideal known messages | 2,048 | 64 | 16,384 | 3,280 | 131.354 |

The `n=630` ordinary-LWE model and the published block-law
models give distinct results. The former changes the secret
law and cost model and returns a figure below 128 bits. The
actual distributions, circular gadget relation, FFT exposure
and any CKKS bridges remain unsupported by these queries.
The degree-1,024 result remains an encrypted component
experiment. Batch 106 is the bounded encrypted accuracy
test for the `n=630`, `N=2,048` alternative. An accepted
security-normalized comparison requires coverage of the
realized laws and a complete, paid return under the same
numeric contract. The geometry alone closes neither gate.
[Batch 106 protocol](106-raised-cubic-parameters.md) · [Block-law estimator inputs](https://eprint.iacr.org/2023/958.pdf#page=9)

```sh
python3 -B -m experiments.stories_cubic_security_screen \
  --verify benchmarks/batch-104-cubic-security-screen.json

tfhe_module="$(go env GOMODCACHE)/github.com/sp301415/tfhe-go@v0.6.2-0.20261130111809-1aaad14d98de"
python3 -B -m experiments.stories_cubic_security_screen \
  --tfhe-module "$tfhe_module" \
  --verify benchmarks/batch-104-cubic-security-screen.json

# Optional reproduction in the existing Sage/Singular environment.
estimator_root="$PWD/../prune-fhe/build/session-v2/estimator"
sage_root="$estimator_root/sage"
PATH="$sage_root/bin:$PATH" \
SINGULARPATH="$sage_root/share/singular/LIB:$sage_root/lib/singular/MOD" \
python3 -B -m experiments.stories_cubic_security_screen \
  --tfhe-module "$tfhe_module" \
  --estimator "$estimator_root/lattice-estimator" \
  --sage-python "$sage_root/bin/python"
```

The core replay checks the exact geometry against the archived
key headers and parameter pin, and recomputes the heuristic.
The optional environment supplies Singular on `PATH` and its
data search path. An initial invocation without these failed
before starting estimates. It supplied no numerical results.
