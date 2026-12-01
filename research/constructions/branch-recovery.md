# Auxiliary capacity for flipped-branch recovery

## Abstract

In a split quadratic tower the retained branch can support multiplication, but a branch swap changes which information is needed. Exact swap recovery on the full phase space requires a label alphabet as large as the missing branch. The bound holds over a composite residue ring and for arbitrary, possibly nonlinear, labels. A restricted even domain avoids that cost only while the admissible ciphertext phase stays even. A unit error in the odd coefficient breaks this condition in a concrete composite-modulus fixture.

## Full-space bound and tightness

Let \(S\) be any commutative ring and write \(\chi(e,o)=e+uo\), \(\tau(e,o)=e-uo\). In the split quadratic arithmetic \(u^2=y\), these are evaluations at the two roots of \(X^2-y\). Consider storing \((\chi(p),L(p))\) for phase \(p\), with an arbitrary label \(L\) and decoder \(D\) satisfying \(D(\chi(p),L(p))=\tau(p)\) on the specified domain. Public parameters and external inputs are fixed.

At retained value \(r\), every \(o\in S\) gives the state \(p_r(o)=(r-uo,o)\). Its opposite value is \(r-2uo\). If \(2u\) is a unit, distinct odd coordinates give distinct opposite values. Therefore the labels in this fiber are all distinct. Across different fibers the retained value itself distinguishes the states, so the complete stored representation is injective. For finite \(S\) this requires at least \(|S|\) labels. Storing \(\tau\) as the label attains the bound. If \(S\) is represented by \(m\) coefficients modulo \(Q>1\), an alphabet of \(k\) such coefficients has \(Q^k\) elements and must have \(k\ge m\). In particular this holds when \(Q\) is composite. The conclusion counts exact phase information, independent of field rank and without a linearity assumption on the label.

If the stored state supports an exact public operation whose iterate swaps the branches, composing its updates and taking the final retained component supplies the same decoder \(D\). The bound therefore also covers such exact rotation interfaces on the full phase domain. This inference concerns labelled phase state. In a ciphertext format, every extra message-dependent state component belongs in the reconstruction input and any security and traffic model must count its own costs. [Frozen targets](../batches/012-branch-recovery.md) · [Lean proofs](../../Mollu/BranchRecovery.lean) · [Previous iteration obstruction](../../Mollu/BranchProjection.lean)

## Restricted domains

For any phase domain \(D_0\), let \(T_r=\{\tau(p):p\in D_0,\ \chi(p)=r\}\). A label can be reused inside a retained fiber precisely when the opposite values agree. Across different \(r\), the same label can refer to different opposite values. Thus for finite domains the smallest label alphabet has size \(\max_r |T_r|\). To attain it, enumerate the reachable opposite values in each fiber and assign them distinct labels. The decoder uses that fiber's enumeration. Lean proves the factorization condition and the per-fiber lower bound. Computing these label assignments homomorphically requires a separate algorithm.

The even phase subring \(o=0\) has \(T_r=\{r\}\) in each nonempty fiber. Its product satisfies \((e,0)(a,0)=(ea,0)\). Addition and the branch swap also preserve the subring. It can be an invariant for even ciphertext phases with even errors and operations that preserve evenness. Merely requiring even messages leaves open whether the actual noise stays in that subring. The unit premise matters too. In \(\mathbb Z/15\mathbb Z\) with \(u=3\), the image of multiplication by \(2u=6\) has five elements, so each full fiber needs only five distinct labels for the opposite value. In characteristic two the two values coincide. [Lean restricted-domain criterion](../../Mollu/BranchRecovery.lean)

## Exact composite witnesses

The reference exhausts one full retained fiber of the degree-two coefficient ring modulo \(15\), using tower relation \(X^2=1\) and \(u=1\). All 225 odd-coordinate choices give distinct opposite values. A single residue coordinate has 15 values and two can encode the whole fiber.

For an actual negacyclic root, take \(S=(\mathbb Z/697\mathbb Z)[Y]/(Y^2+1)\), where \(697=17\cdot41\), and \(u=56-56Y\). The full square is \(-6272Y\equiv Y\), and \(2u\) is a unit because \(Y\) and 2 are units. Fix the coefficient scale at 8. The even plaintext coefficient vectors \((0,0)\) and \((-7,7)\), with pre-projection coefficient errors zero and \(X\), produce phases \(0\) and \(-u+X\) in the quadratic tower. The second input has coefficient error one and its even component is exactly the scaled plaintext. Both phases have retained value zero. Their flipped components are zero and \((-112,112)\) in centered coefficient order. Any estimate of the intended input vector based only on that retained value has worst-case \(\ell_\infty\) error at least \(7/2\) on these two inputs, in plaintext coefficient units.

The exact reference checks a pair of affine ciphertexts at a common source secret and common mask in two separate hypothetical input worlds. The projected ciphertexts agree component by component. This is a coupling for the example, not a proposal to reuse an encryption mask. With a uniform source mask, the projected mask is uniform because \(\chi\) is surjective, and the projected body depends on the phase only through \(\chi\). Thus the projected ciphertext distributions also coincide in the two worlds in that model.

For the three scaled even messages \(0,\pm u\) and three odd errors \(0,\pm X\), direct enumeration of nine phases finds three distinct opposite values in the retained-zero fiber. Revealing the odd-error coordinate would attain three labels in this toy domain, via \(\tau=r-2uo\). Restricting to even errors and even phases in this particular fixture gives one label. The full degree-two phase domain over \(697\) needs \(697^2=485{,}809\) labels. These counts describe the exact domains; they do not provide a practical way to extract an encryption error or a secure encoding of a label. [Reference](../../experiments/branch_recovery.py) · [Exact evidence](../../benchmarks/batch-012-branch-recovery.json) · [Lean composite checks](../../experiments/ReferenceBranchRecovery.lean)

## Connection to the coefficient error bound

For an even degree \(2h\), write an integer representative by even and odd arrays \(e,o\) indexed by \(\operatorname{Fin}(h)\). The explicit coefficient-one fold of the full square sums the four parity products. Exponents 1 and \(2h+1\) contribute with signs \(+\) and \(-\). The two same-parity sums vanish. In either mixed sum at index \(i\), the contributing index is \(-i\) modulo \(h\), and \(i=0\) is the only positive contribution. Lean connects the full signed fold to the earlier formula \(2\sum_i e_i o'_i\).

Integer casting to \(\mathbb Z/Q\mathbb Z\) commutes with that full fold. If the coefficient-one result of the modular square is one, the earlier divisibility premise follows and the squared integer coefficient norm is at least \(Q-1\). In the composite example the folded value is \(-6272\), the energy is \(6272\), and the lower bound is \(696\). The remaining Lean implementation connection is to identify this fold with coefficient one of the Mathlib monic remainder of the square polynomial by \(Y^{2h}+1\), or the corresponding representative in its generic polynomial quotient. The present proof uses an explicit monomial reduction rule. It supplies the coefficient bound for this representative implementation and leaves the generic quotient API correspondence open. [Lean coefficient bridge](../../Mollu/NegacyclicLift.lean)

## Prior work and decision

Gentry, Halevi, Peikert and Smart construct field switching with trace-weighted linear maps and an explicit change of secret. A normalized trace retains the mean of the two branches and changes the output contract. Stange §4.1 shows sample transport along ring quotient homomorphisms and explains why the transported error may be spread widely. That entails analyzing the pushed-forward secret and error, which the present capacity and coefficient bounds do not characterize. The label argument is a special case of zero-error coding with decoder side information, where conflicts arise exactly inside one retained fiber. No general information-theoretic novelty or cryptographic reduction follows. [GHPS §§2.1.3, 3.3](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf) · [Stange §4.1](https://math.colorado.edu/~kstange/papers/Stange-ring-BKW-newer.pdf#page=7) · [Witsenhausen, IEEE TIT 1976](https://doi.org/10.1109/TIT.1976.1055607)

Reject a generic exact branch-swap repair with fewer auxiliary phase coordinates than the missing branch. Preserve restricted designs for domains with provably small \(T_r\) after adding encryption errors and all admitted operations. The next useful construction must exhibit such an invariant for the actual ciphertext representation, with secure generation and propagation of the accompanying state.

## Reproduction

Pinned Lean 4.29.1 compiled both modules and the composite witnesses. The injection proofs use propext and Quot.sound. The remaining six frozen declarations also use Classical.choice. The pinned standalone nanoda checker replayed the recovery declarations and the coefficient declarations in separate dependency closures of 7,336 and 6,138 declarations.

Use the repository's pinned Lean toolchain and Python 3.10 or newer.

~~~sh
lake build
lake env lean experiments/ReferenceBranchRecovery.lean
mkdir -p .check
python3 -m experiments.branch_recovery > .check/branch-recovery.json
diff -u benchmarks/batch-012-branch-recovery.json .check/branch-recovery.json
~~~
