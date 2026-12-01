# Batch 002 sparse refresh and precision targets

Frozen 2026-12-02 before proof development and final timing. The profile uses a standard CKKS ring with sparse complex packing. Its native CoeffsToSlots stage repacks two real halves into one widened slot vector. Its SlotsToCoeffs stage first recombines those halves. Adjacent factors can be fused only in the same clear linear operator domain.

## Periodic lift at the SlotsToCoeffs output interface

Let $G,H$ be finite additive commutative groups, $\pi:H\to G$ an additive homomorphism, and $\sigma:G\to H$ a section with $\pi(\sigma u)=u$ for every $u$. For a semiring $R$, public diagonal table $A:G\to G\to R$, and $x:G\to R$, define the lift on $H$ by

$$
  (\mathrm{lift}\,A)_k(j)=\sum_{u\in G:\,\sigma u=k} A_u(\pi j).
$$

The target theorem states that for every $j:H$,

$$
  \mathrm{apply}(\mathrm{lift}\,A)(x\circ\pi)(j) =
  \mathrm{apply}(A)(x)(\pi j).
$$

No homomorphism property of $\sigma$ is required. Instantiate the statement with $H=\mathbf Z/(2n)$, $G=\mathbf Z/n$, and the usual representatives $0,\ldots,n-1$. It concerns a periodic widened input $x\circ\pi$. A vector with independently populated real and imaginary halves does not meet this premise. Verification of the StC implementation's output layout is a separate executable obligation.

## Segmented complex error

Write a clear suffix as complex matrices $L_1,\ldots,L_m$ applied in execution order. Let $L_{>s}=L_m\cdots L_{s+1}$, with identity for the empty suffix. Let a pointwise function $p$ approximate the ideal reduction $h$ on a specified domain in widened slot units, and let the implementation supply error vectors $e_{\rm em}$ after the polynomial and $e_s$ after each linear segment. For common $z$ in the approximation domain, define $y_0=p(z)+e_{\rm em}$ and $y_s=L_s y_{s-1}+e_s$. The target is the exact residual decomposition

$$
 y_m-L_{>0}h(z)
   = L_{>0}(p(z)-h(z)) + L_{>0}e_{\rm em}
     +\sum_{s=1}^m L_{>s} e_s.
$$

For nonnegative componentwise bounds $B_{p,j},B_{{\rm em},j},B_{s,j}$ on the complex norms of these terms before suffix propagation, every output row $i$ has error at most

$$
 \sum_j |(L_{>0})_{ij}|(B_{p,j}+B_{{\rm em},j})
   + \sum_{s=1}^m\sum_j |(L_{>s})_{ij}|B_{s,j}.
$$

This includes the empty suffix. Intermediate layouts can be represented on one fixed widened finite slot set. The conditional bound excludes input encoding and scale/lift errors against original plaintext, unless these are separately bounded and pulled into the residual. A CPU trace estimates individual terms at sampled inputs. A continuous certificate needs proven admissible domains, outward bounds for the polynomial and its input disturbances, a level-specific error bound for homomorphic evaluation, and a failure probability model for domain escape. Runtime choices use public bounds and catalog entries.

## Experiment contract

Use the exact same input, CtS prefix, key exposure, modulus chain, scale and desired projection across tested schedules and EvalMod modes. Record supported scope, application mask support, actual level and scale, whole-workload key union, operation counts, and interleaved CPU measurements. Retained-level outputs and outputs dropped to a common level are distinct comparisons. Composition of adjacent clear maps does not supply equality of encrypted intermediate ciphertexts or error terms.
