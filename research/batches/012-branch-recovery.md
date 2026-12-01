# Batch 012 · Auxiliary state for recovering a discarded branch

Frozen 2026-12-02 before proof development. Follow FHE-012's single-branch projection. Let \(S\) be a commutative ring, let \(p=(e,o)\), and write \(\chi(p)=e+uo,\ \tau(p)=e-uo\). The arithmetic interpretation is evaluation at opposite roots when \(u^2=y\). The recovery question uses only the stated maps and a deterministic exact decoder. Label values can be arbitrary sets, including nonlinear or mixed-precision metadata.

## Recovery targets

- **Mollu.BranchRecovery.fiber_injective.** If \(2u\) is a unit and \(D(\chi(p),L(p))=\tau(p)\) for all \(p\in S^2\), then \(o\mapsto L(r-uo,o)\) is injective for every fixed \(r\in S\). Recovering the other branch requires resolving each point in each retained fiber.
- **Mollu.BranchRecovery.state_injective.** Under the same hypotheses, \(p\mapsto(\chi(p),L(p))\) is globally injective.
- **Mollu.BranchRecovery.fiber_card_le.** If the label set is finite, \(\lvert S\rvert\le\lvert L\text{ alphabet}\rvert\). For finite \(S\), using \(L(p)=\tau(p)\) attains the bound. **Mollu.BranchRecovery.coordinate_count_le** gives \(m\le k\) when \(\lvert S\rvert=Q^m,\ Q>1\) and the label uses \(k\) coordinates in \(\mathbb Z/Q\mathbb Z\), including composite \(Q\).
- **Mollu.BranchRecovery.restricted_restore_iff.** For any admissible phase map \(p:I\to S^2\) and label function on \(I\), an exact decoder exists precisely when any two indices agreeing in their retained value and label also agree in their flipped value. **Mollu.BranchRecovery.restricted_fiber_card_le** bounds the number of different flipped values in each retained fiber by the finite label size, with no unit premise. A restricted state needs only those distinctions.
- For finite admissible phases, distinguish flipped values within each fiber using the same pool of labels across fibers. This gives the sharp maximum-fiber cardinality in the set model. Check a restricted even-phase invariant and a collision after a genuine coefficient error of magnitude one, even though both ideal messages are even. The collision uses a composite coefficient modulus and a real modular root of \(Y\). Fix all public inputs when evaluating labels.

## Concrete convolution targets

Write an integer degree-\(2h\) representative as \(\sum_i e_i Y^{2i}+o_iY^{2i+1}\) for \(i\in\operatorname{Fin}(h)\), \(h>0\). For its square, define the concrete coefficient-one fold by summing the four parity products over both indices. A monomial of exponent \(1\) contributes positively, one of exponent \(2h+1\) negatively, and every other exponent contributes zero after reduction by \(Y^{2h}=-1\).

- **Mollu.NegacyclicLift.folded_square_coeff_one.** The full four-sum integer fold equals the earlier \(2\sum_i e_i o'_i\), where \(o'_0=o_0\) and \(o'_i=-o_{-i}\) otherwise.
- **Mollu.NegacyclicLift.energy_of_modular_square_coeff_one.** If the same explicit coefficient fold of the coefficientwise casts to \(\mathbb Z/Q\mathbb Z\) equals one, for \(Q>0\), then the integer lift's energy is at least \(Q-1\). Thus an explicit full square in a verified coefficient-representative implementation can supply the earlier bound's premise for a square root. A connection to Mathlib's generic quotient-ring multiplication is optional and must have its own proof.

Use an exhaustive finite set of composite label values and an independent exact product computation for the actual noise crossing. Compare with GHPS trace and Stange's sample transport. The capacity result concerns exact information in phase representations. Any ciphertext byte, security, statistical or performance claim needs its own model. [Field switching §§2.1.3 and 3.3](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf) · [Stange §4.1](https://math.colorado.edu/~kstange/papers/Stange-ring-BKW-newer.pdf#page=7) · [Prior branch construction](../constructions/branch-projection.md)
