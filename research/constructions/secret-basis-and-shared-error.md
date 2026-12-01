# Secret features and shared error in small encrypted graphs

Batch 013 changes two kinds of state. The first oracle lets a ciphertext
retain automorphic secret monomials until a consumer needs a canonical basis.
The second tracks common error sources when multiple outputs are compared.
Both pilots use a fixed public graph and public decisions.
[Frozen specification](../batches/013-basis-and-shared-error.md)

## Automorphic secret features

Let σ be an automorphism of order k. Use a coefficient ring R and let
the feature α in ℕᵏ evaluate to ∏ᵢ σⁱ(s)^αᵢ. A ciphertext represented by
a map from features to R has phase equal to the sum of coefficients times
their feature values. Addition joins supports. Multiplication convolves
coefficients and adds exponent vectors, merging equal labels. Applying σ
rotates the feature vector and applies σ to each ring coefficient. A row
with phase α(s)+η under s substitutes the removed feature. Its contribution
to the new phase error is the removed coefficient times η in the direct
row fixture. A cryptographic implementation needs a gadget expansion and all
row-level errors and lowering terms.

The finite oracle enumerates every eligible partial conversion on the fixed
graph with at most five stored terms. It keeps the exact key identities,
the live feature supports, the previous operation counts and the conversion
sites. The measured quantities here are analytical counts. Ring products
count ciphertext coefficient products only. Conversions are priced separately,
including one feature evaluation-key identity, and no hoisting saving is
assumed. Every comparison restores the canonical output. The scalar model
uses a fixed noiseless exact row and makes no encryption, precision, latency
or security claim.

| Workload | Eager conversions | Degree-only lazy conversions | Generalized conversions | Rewritten lazy conversions |
| --- | ---: | ---: | ---: | ---: |
| Rotated product plus independent private product | 4 | 3 | 3 | 3 |
| Mixed rotation/multiplication round trip | 3 | 3 | 2 | 2 |

In the first graph, factoring the common rotation through multiplication
halves coefficient automorphisms from four to two at the same eight ring
products. In the second graph, the generalized plan that uses two
conversions requires five coefficient automorphisms, four peak terms and
two new key identities. The rewritten lazy plan requires two, three and one,
respectively, at the same four ring products. This rejects a gain over the
tested strong baseline on either graph. The experiment checked every
intermediate phase for the selected plans on 20 independently generated
inputs per graph over the degree-eight negacyclic ring modulo 17. Exponent
five gives the automorphism of order four. Master seed `2026120213`.
[Executable oracle](../../experiments/secret_basis.py) · [Raw counts and exact key schedules](../../benchmarks/batch-013-secret-basis.json)

HEIR discusses arbitrary bases and describes an implemented ILP that tracks
degree and canonically linearizes rotation inputs. Ordinary automorphism
commutation and lazy relinearization are essential controls. The tested
oracle falls short of a separately secure new scheme. It leaves mixed-feature
keys, row batching and realistic graphs with fan-out across multiple output
bases as separate hypotheses.
[HEIR relinearization design](https://heir.dev/docs/design/relinearization_ilp/)

## Shared nonlinear parent and a score contrast

For two score errors $B_1\xi+r_1$ and $B_2\xi+r_2$, where every shared source
satisfies $|\xi_i|\le1$, Lean proves
$|e_1-e_2|\le\sum_i|B_{1i}-B_{2i}|+E_1+E_2$ whenever $|r_j|\le E_j$.
The theorem is deterministic. Shared identifiers represent actual common
randomness or values with equal accounting units. It is tight for the
unrestricted rectangular uncertainty set when the local remainders can range
independently within their bounds.
[Lean theorem](../../Mollu/SharedError.lean)

For an example with a nonlinear node, compute both $x^2+2x$ and $x^2+x$
from one encrypted parent for the square. Given $|x|\le2$,
$|\delta|\le 10^{-3}$ and local square error at most $5\cdot10^{-4}$,
the square's total error is bounded by $0.004501$. The scalar score bounds
are $0.006501$ and $0.005501$, giving $0.012002$ for a contrast. Tracking
the common square and common input error gives $0.001$ for the contrast
with exact final additions. These values are consequences of stated abstract
inputs. The test does not establish those primitive CKKS bounds. A signed
margin is certified only when the nominal gap exceeds its contrast bound.
If only the margin is needed, explicitly evaluating the simplified
contrast $x$ matches this bound. If separate scores are outputs, sharing
identities can improve their margin certificate without changing the
computation.

The executable pilot encrypts 32 real values packed as complex CKKS slots.
Dropping the input by one level and rescaling its square give exactly the
same scale, 2,146,959,361. Both score ciphertexts use the same squared
parent with equal gain. Encrypted subtraction of the scores equals the
level-dropped input in all RNS coefficients and matches its level,
scale, NTT flag, degree, and slot count. Maximum sampled absolute complex error was
$1.122\cdot10^{-7}$ and $9.150\cdot10^{-8}$ on the two scores, and
$2.081\cdot10^{-8}$ on the contrast. The recorded complex RMS includes the
imaginary residual, independent of the real score projection used in the
Lean theorem. The local test uses insecure degree 256, public seed
`2026120210` with fixture label `batch013/shared-square`, and fresh
system-entropy relinearization keys. It estimates no tail probability.
[Encrypted test](../../experiments/ckks/shared_error_test.go) · [Raw CKKS error](../../benchmarks/batch-013-shared-error-m1-max.json)

The bound uses standard affine arithmetic and deterministic uncertainty
propagation. Applying it across the actual CKKS score graph requires
validated encoding, rescale and switch-source identities. A repeat key
alone does not determine equal downstream error. Distinct digits and
rounding can produce different contributions. The pilot motivates a typed
score analyzer that retains public shared sources through an encrypted
nonlinear parent. The certified refresh catalog remains empty.
[Affine arithmetic survey](https://www.ic.unicamp.br/~stolfi/EXPORT/projects/affine-arith/Welcome.html) · [Costache et al. CKKS error components](https://eprint.iacr.org/2022/162) · [Composable CKKS estimates](https://eprint.iacr.org/2024/853)

## Reproduce

~~~sh
python3 -m experiments.secret_basis
cd experiments/ckks
GOMAXPROCS=2 MOLLU_SHARED_ERROR_REPORT=/tmp/mollu-shared-error.json \
  go test -p=2 -run '^TestSharedSquareMargin$' -count=1 -v .
~~~
