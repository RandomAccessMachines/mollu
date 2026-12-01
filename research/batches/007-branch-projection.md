# Batch 007 · A single branch of the quadratic tower

Frozen 2026-12-02 before proof development. This follows the even-channel projection and projected product in FHE-007 and FHE-010. Test whether a public quadratic-root evaluation can halve a ciphertext phase while supporting products and keeping an error regime suitable for smaller-ring computation. The target arithmetic uses the retained branch as its output. Preserve both the positive split-domain case and any failures in the negacyclic tower.

## Algebraic targets

Over a commutative ring \(S\), use pairs \((e,o)\) with the existing quadratic multiplication for \(X^2=y\). Let \(\chi_u(e,o)=e+uo\), and let the involution \(J(e,o)=(e,-o)\).

- **Mollu.BranchProjection.project_mul_iff.** For every \(u,y\in S\), preservation of multiplication on every pair of operands is equivalent to \(u^2=y\). The section \(e\mapsto(e,0)\) gives surjectivity without any assumption on \(y\).
- **Mollu.BranchProjection.project_affine_phase.** If \(u^2=y\), applying the branch map to \(b+as\) in the quadratic tower gives \(\chi_u(b)+\chi_u(a)\chi_u(s)\) in \(S\). The switch is public and componentwise. The phase identity covers deterministically transformed samples.
- **Mollu.BranchProjection.flip_does_not_factor.** If \(2u\ne0\), there is no function \(f:S\to S\) with \(f(\chi_u(c))=\chi_u(Jc)\) for every \(c\). This includes arbitrary nonlinear repairs from the retained value alone.
- **Mollu.BranchProjection.flip_iterate_does_not_factor.** If a power of a public action equals \(J\), the action also cannot factor through \(\chi_u\) under \(2u\ne0\). In the power-of-two negacyclic case, test the corresponding obstruction for every nonidentity power of the usual cyclic rotation generator \(5\).

## Error target

Let \(S_Q=(\mathbb Z/Q\mathbb Z)[Y]/(Y^m+1)\) with even degree \(m=2h\ge2\). Any integer coefficient lift of a modular root \(u^2=Y\) is a pair of even and odd coefficient arrays \((e_i,o_i)_{i\in\mathbb Z/h}\). Its squared coefficient norm is \(\sum_i(e_i^2+o_i^2)\). Index the odd array by the signed permutation \(o'_0=o_0\) and \(o'_i=-o_{-i}\) for \(i\ne 0\). The \(Y\) coefficient of the negacyclic lift square is \(c_1=2\sum_i e_i o'_i\), with the negative sign coming from exponents \(m+1\).

- **Mollu.BranchProjection.square_root_energy.** For every positive integer \(Q\), every \(h\ge1\), and all integer arrays \(e,o\) with the stated \(c_1\), if \(Q\mid(c_1-1)\) then \(Q-1\le\sum_i(e_i^2+o_i^2)\). This is a deterministic lower bound for every lift. The input unit error \(X\) maps to the root \(u\), so a uniform small-noise claim has to withstand that error. The bound does not predict an average error or a failure probability.

The exact reference will independently compute the full negacyclic square and the displayed coefficient. Enumerate all root sign choices at small NTT primes and on a product modulus. Include a genuine small-root case \(y=1\), a negacyclic case with no root, and a two-phase branch-swap witness. Compare with retaining both branches and with the earlier even projection at their respective output contracts. Test finite samples of public projection of affine ciphertext pairs and ordinary arithmetic in the retained ring. Finite samples are correspondence evidence.

## Prior work and decision gate

Field switching uses trace-weighted linear maps and separate changes of secret. Stange §4.1 gives exact sample transport under quotient ring homomorphisms and discusses error spreading. Both precede the algebraic transport mechanism. The bounded question is an all-branch integer coefficient lower bound and the factorization condition for this fixed quadratic tower. Carry the candidate forward only if a retained-branch workload can account for its error, permitted automorphisms and new key distribution. Scope excludes general claims about field switching, CRT representations and FHE security. [Field Switching §§2.1.3 and 3.3](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf) · [Stange §4.1](https://math.colorado.edu/~kstange/papers/Stange-ring-BKW-newer.pdf#page=7)
