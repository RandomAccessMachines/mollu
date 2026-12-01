# Batch 014 shared-score decision protocol

Frozen on 2026-12-02 before implementation and encrypted runs. Start from Mollu
`00bad59`. A trusted client requires both real score outputs and may abstain
from identifying their winner. Evaluation follows one fixed graph. Range and
precision parameters are public. The client uses the decoded real contrast.

## Claim

For separately encrypted inputs x and y, let S = x² and T = y. Compute one
encrypted square with degree-two multiplication, exact relinearization and
a one-prime rescale. Compute T by exact switching from the second independent
secret to the square's secret at the output level. Return both score
ciphertexts L = 2S + T and R = S + 2T. Their contrast S − T still requires
both primitives on generic inputs. Tracking one realized source per shared
node gives a contrast radius E_S + E_T. Adding the marginal radii of the two
scores gives 3(E_S + E_T). Compare to the strong baseline that derives and
uses the same S − T bound by common-subexpression elimination and direct
algebraic simplification. Require equal metadata and componentwise output
identity for the direct contrast on the shared execution. Expect the strong
baseline to tie. A margin decision can improve over marginal accounting
without claiming extra homomorphic computation savings.

Freeze these theorem targets in `Mollu.SharedScore`. For complex x, dx, k, r
and real X, e, K, R with `‖x‖ ≤ X`, `‖dx‖ ≤ e`, `‖k‖ ≤ K`, `‖r‖ ≤ R`,

```lean
theorem square_error_envelope (x dx k r : ℂ) (X e K R : ℝ)
    (hx : ‖x‖ ≤ X) (hdx : ‖dx‖ ≤ e) (hk : ‖k‖ ≤ K) (hr : ‖r‖ ≤ R) :
    ‖((x + dx)^2 + k + r) - x^2‖ ≤ 2 * X * e + e^2 + K + R
```

For complex shared values S, T and observations S', T', use real-score
contrast `contrast S T := ((2*S+T) - (S+2*T)).re`. Assume the complex
error norms of S' and T' are bounded by E_S and E_T. The contrast theorem
proves the magnitude and both signed decisions.

```lean
theorem contrast_decision (s t observedS observedT : ℂ) (es et : ℝ)
    (hs : ‖observedS - s‖ ≤ es) (ht : ‖observedT - t‖ ≤ et) :
    |contrast observedS observedT - contrast s t| ≤ es + et ∧
    (es + et < contrast observedS observedT → 0 < contrast s t) ∧
    (contrast observedS observedT < -(es + et) → contrast s t < 0)
```

Both results are deterministic conditional on supplied primitive bounds.
Use exact coefficients for the message and interpret their complex
canonical embeddings as the input contract. Keep FFT and float conversion
separate from the ideal real decision. Any measured decoder cushion is
reported separately and cannot be used as a universal FFT error proof.

## Fixture and gates

Use the first two archived Q primes, the archived one-prime P, and
\(\Delta=q_1\). Run N=256 and N=32768, with all standard complex slots.
Use two independent fresh fixed-weight H=N/2 ternary secrets and fresh
uniform masks with the pinned truncated-Gaussian errors. The trusted client
checks exact phase residuals. Choose x and y as fixed small real-symmetric
integer polynomials with coefficient L1 caps \(\Delta/3\) and \(\Delta\).
No CKKS encoder is used for the input message. Use an exact rational
envelope from the public sampler support and coefficient bounds, including
headroom for every interpreted phase. Computation must use actual
relinearization, rescale and second-secret switching. Check two encrypted
score outputs, the direct contrast, and the centered residual equations
at their actual levels. All sampled complex errors must be finite and
respect the declared analytic budgets with an explicit numeric replay
tolerance.

Freeze four shapes at each degree. Calibration uses a positive constant
contrast offset of 64,000 (N=256) or floor(3Δ/8) (N=32768). Held-out shapes
use +76,000, −78,000 and +10,000 (N=256), or floor(5Δ/12),
−floor(13Δ/32), and floor(Δ/8) (N=32768). X coefficients at each degree
vary around Δ/4 and y around Δ/16 minus the offset. Their sparse symmetric
harmonics and amplitudes are chosen from fixture index alone and at most
4,096 per individual coefficient. Keys and ciphertext randomness are
fresh for each shape. Require newly decided slots in both held-out sign
directions where the marginal bound abstains. Require the final near-tie
fixture to abstain and all certified signs to agree with the ideal
reference. One pass per frozen shape, no tuning on held-out outcomes.
This is a correctness test rather than a timing comparison.

Conclude a scoped margin-accounting improvement if the gates hold.
Record the tie or loss against direct contrast, any backend checks that
remain sampled, and the absence of a deployment-security, uniform FFT,
throughput or certified refresh-mode claim.
