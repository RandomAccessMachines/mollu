# Conditional shared-score winner certificates

Batch 014 retains both encrypted scores in a near-tie decision. One shared square
still appears in their contrast, together with a separately switched private
input. The shared-source envelope changes the trusted client's decision relative
to summing marginal error bounds. Common-subexpression elimination and direct
contrast simplification achieve the same bound with the same expensive homomorphic
work. The study locates a useful way to account for errors and closes this graph
as evidence for a faster execution path. [Frozen protocol](../batches/014-shared-score-spec.md)

## Graph and source identities

Let \(u_x,u_y\) be exact integer polynomials in the standard negacyclic ring.
Interpret their canonical embeddings divided by \(\Delta=q_1\) as the
input slots \(x,y\). Require \(\|u_x\|_1\le\Delta/3\) and
\(\|u_y\|_1\le\Delta\). The fixture uses real-symmetric coefficients,
so ranking uses real scores while primitive error bounds cover complex slots.
Exact coefficient messages remove an approximate encoder from the contract.

Square x using degree-two multiplication, relinearize from the quadratic
secret feature, and rescale from \(Q=q_0q_1\) to \(q_0\). Independently
encrypt y under a second secret and key-switch it to the score secret at
\(q_0\). Call the two node values \(S,T\) and their encrypted approximations
\(\hat S,\hat T\). The requested scores are \(L=2S+T,R=S+2T\).
The same level and scale permit exact integer combinations without another
rescale or rounding source. Both scores together determine S and T, and the
contrast retains both terms. The operation count is one private square, one
relinearization, one rescale, and one second-input switch on either strongest
path. An explicit contrast is an analytical control and a diagnostic
ciphertext comparison. The trusted client already has both decoded scores.

The error sources for S are x encryption noise, propagated through one square,
quadratic key-switch error, and rescale error. They travel with gains 2 and 1
to the respective outputs. The sources for T are its input noise and switch
error, with gains 1 and 2. Source identity comes from reusing the same
ciphertext nodes, with equal scales and exact final additions. Reuse of a
gadget bank alone supplies no such identity. This reasoning allows correlated
sources and uses pathwise bounds.

For radii \(E_S,E_T\), marginal comparison uses
\(3(E_S+E_T)\). Combining the coefficients first gives a contrast radius
\(E_S+E_T\). A client can declare a winner if the absolute observed real gap
exceeds that radius. The two-output error model still charges both full
score envelopes individually. This is standard affine error accounting.
The explicit direct contrast \(S-T\) gives the same decision rule.
[Affine arithmetic](https://www.ic.unicamp.br/~stolfi/EXPORT/projects/affine-arith/Welcome.html) · [Precision components](https://eprint.iacr.org/2022/162) · [Composable CKKS noise estimates](https://eprint.iacr.org/2024/853)

## Primitive bounds and checks

The active parameter values are \(q_0=1099512938497\),
\(q_1=2147352577\), and \(P=72057594038321153\). Both secrets have
fixed ternary weight \(H=N/2\). The pinned default discrete Gaussian
truncates the pre-rounding magnitude at 19.2 and rounds to the nearest
integer, so coefficient support bounded by \(e_c=20\) is conservative.
Fresh masks and error polynomials use native entropy. RNS residues are
integers throughout their generation and analysis.
[Default error distribution](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/params.go) · [Sampling and rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go)

For an exact switch using singleton digits, let \(d_i\) be the centered mask
digit for \(q_i\) and \(\eta_i\) the error of its gadget row. Let
\(\rho_b,\rho_a\) be the centered P residues of the two accumulated
components. The integer phase residual lifts as

\[
E_{\mathrm{ks}} =
\frac{\sum_i d_i\eta_i-\rho_b-\rho_a s}{P}.
\]

The numerator is divisible by P coefficientwise. The Go fixture reconstructs
each actual row phase in QP, subtracts the supported payload and checks the
bounded signed error and all its residues. It then rebuilds the numerator
using an independent digit extraction and verifies both divisibility modulo
P and the centered residual equation modulo Q. Degree-two relinearization
switches the quadratic term alone and adds back the untouched body and
linear term. It is separate from the second-input switch.

From \(\|d_i\|_\infty\le(q_i-1)/2\),
\(\|\eta_i\|_1\le Ne_c\), and
\(\|s\|_1=H\), a public bound in coefficient units is

\[
B_{\mathrm{ks}}=\frac{Ne_c\sum_i(q_i-1)}{2P}+\frac{1+H}{2}.
\]

This bound uses sampler support, without substituting measured noise or
conditioned-on-key estimates for a uniform premise. The two switches have
different active Q bases and their outputs have different scales. The
quadratic key-switch bound converts through \(N/\Delta^2\) in slot units.
For the second input it converts through \(N/\Delta\).

In the rescale, let \(r_b,r_a\) be the centered \(q_1\) coefficients of
the two input components. The exact equation in \(q_0\) is
\(q_1\phi(\text{out})=\phi(\text{in})-r_b-r_a s\).
The harness checks this equation independently of the backend rescale and
records both remainder norms. The rescale's component-wise round errors
give a slot bound \(N(1+H)/(2\Delta)\). This uses the negacyclic convolution
inequality and a triangle bound on canonical embeddings at unit roots.
[CKKS rescale implementation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L477-L517)

Each encryption contributes at most \(Ne_c/\Delta\) to a slot. For
\(\|x\|\le X\) and input error \(\|\delta_x\|\le\epsilon\),
the square expansion contributes \(2X\epsilon+\epsilon^2\).
The exact rational budget combines these, converts each primitive in
its own units and verifies modulus headroom. Concretely, the square
phase before rescale is within
\((\Delta/3+Ne_c)^2+B_{\mathrm{ks}}\) coefficientwise. The rescaled
square is within that bound divided by \(\Delta\), plus \((1+H)/2\).
The second switched phase is within \(\Delta+e_c+B_{\mathrm{ks}}\)
using its own switch basis. Twice the sum of the last two bounds encloses
both output scores. The replay checks these signed enclosures against
half of the appropriate moduli. It also checks the legacy direct contrast
and the weighted pair agree over the actual output residues, in the same
level, scale, and metadata.

[Lean theorems](../../Mollu/SharedScore.lean) establish the complex square
envelope and the real-contrast certificate for bounded complex primitive
errors. Their interface takes the primitive radii as hypotheses. The above
coefficient derivations justify those radii for the mathematical graph under
the stated encryption and exact-rounding semantics. Sampled backend checks
test the connection to the Go arrays. The actual numeric client classifier
adds a stated \(10^{-10}\) cushion and checks the difference from decoding the
direct contrast. A uniform FFT and float-conversion bound is open.

The evaluated transcript includes two quadratic-source rows at \(q_0q_1P\)
and one independent-source row at \(q_0P\), all encrypted under the same
dense score secret with fresh row masks and errors. The two rows carry the
quadratic secret on their individual Q supports and the independent row
carries its source on the active limb. The experiment estimates no security
and assumes trusted diagnostic decryption. [Executable fixture](../../experiments/ckks/shared_score_test.go)

## Results

All four frozen shapes at both degrees passed the exact phase and numerical
gates. The keys and encryptions are fresh for each shape. The slots of a
shape share the same underlying ciphertext draws.

| Degree | Shared radius | Marginal radius | Contrast max error across shapes | New held-out positive and negative decisions |
| ---: | ---: | ---: | ---: | --- |
| 256 | 0.0000193575 | 0.0000580725 | \(1.87\times10^{-7}\) | 128 positive and 128 negative |
| 32768 | 0.250616 | 0.751847 | \(2.92\times10^{-5}\) | 16,384 positive and 16,384 negative |

The marginal rule abstained on every held-out slot. The shared rule also
abstained on all slots of the held-out near-tie shape at each degree. A
plain sparse-root oracle agrees with the sign on all decided slots. Both
scores were evaluated and decoded, with maximum sampled complex errors at
full degree \(4.60\times10^{-5}\) and \(4.38\times10^{-5}\). The direct
contrast exactly matched the pair's ciphertext RNS coefficients and
metadata and gave the same decisions. The large gap between full-degree
sample errors and the deterministic envelopes is a consequence of using
worst-case coefficient sums at both switch and rescale. There is no
measured savings in modulus, refresh cost, or runtime. The certified
refresh catalog remains empty.

At degree eight, the independent Python oracle checks 256 integer
instances of the quadratic and independent-source switches, modular
centered rescale, and paired/direct score equivalence. Its replay
recomputes the exact rational public budgets and clear-domain intervals
from the recorded degree-256 and degree-32768 inputs. The recorded timing
from the test runner is incidental and no speed conclusion uses it.
[Raw held-out data](../../benchmarks/batch-014-shared-score-m1-max.json) · [Exact oracle](../../experiments/shared_score.py) · [Oracle output](../../benchmarks/batch-014-shared-score-exact.json)

Consider application transfer where both outputs are retained and common
nodes already exist across many comparisons. Replay a real held-out checkpoint
cut against a direct simplified contrast with the same output requirements.
A cheaper refresh or a smaller chain still needs bounded numerical domains
at the actual primitive and a confirmed advantage against that comparator.

## Reproduction

The record uses macOS ARM64, Apple M1 Max and Go 1.25.2 with Lattigo v6.2.0.
The exact replay uses Python 3.12.12.
The two Lean theorem targets pass with Lean 4.29.1 and only
`propext`, `Classical.choice` and `Quot.sound`.

~~~sh
(cd experiments/ckks && GOMAXPROCS=2 MOLLU_SHARED_SCORE_REPORT=/tmp/mollu-shared-score.json \
  go test -p=2 -count=1 -run '^TestSharedScoreDecisionReport$' -v .)
python3 -m experiments.shared_score --report /tmp/mollu-shared-score.json
~~~
