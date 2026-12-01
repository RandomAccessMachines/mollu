# Payload recovery from a shared mask

## Abstract

Publishing two gadget rows with an identical mask can expose a secret-dependent payload. The mask cancels exactly. When the gadget spacing exceeds twice the error-difference bound and modular wrap is excluded, public rounding recovers every payload coefficient. The restricted evaluation-key compression proposal is refuted.

## Model, theorem and ordinary baseline

Work in a commutative ring of residues with coefficient representatives. For base $B$, publish $(a,b_0,b_1)$ with
$$
b_0=-as+t+e_0,\qquad b_1=-as+Bt+e_1.
$$
In a relinearization-inspired case, $t=s^2$. Let $d=B-1$. Then $b_1-b_0=dt+e_1-e_0$. If each error coefficient has magnitude at most $E$, then $|\eta_j|=|(e_1-e_0)_j|\le2E$. For $|t_j|\le M$ and odd $q>2(dM+2E)$, the centered lift gives $w_j=dt_j+\eta_j$ exactly. If $d>4E$, the disjoint intervals identify $t_j$ uniquely and $\lfloor(w_j+d/2)/d\rfloor$ rounds to it, with integer division by 2. Recovery takes a linear number of scalar operations in the coefficient count. [Lean row cancellation, lifting and rounding](../Mollu/Phase.lean)

The ordinary key-switching phase lemma has a distinct interface. If digits expand the old linear component and each fresh key row decrypts to its specified gadget times the source secret plus error, the output phase is the original phase plus the digit-weighted errors. The algebra holds independently of how rows are sampled. A security argument needs the joint distribution, including all key-dependent payloads. Upstream evaluation-key seeding can generate and reconstruct a stream of distinct masks. Compressing seed storage and repeating a mask have different joint distributions. [Lean switching identity](../Mollu/Phase.lean), [Pinned Lattigo evaluation-key generator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go)

## Security experiment and counterexample

The toy challenge chooses an independent uniform bit and a uniform ternary length-two secret. In the two branches the shared-mask rows use $t=0$ or $t=s^2$. Both branches draw bounded errors with the same independent ternary-coefficient distribution. The challenger releases the mask and both rows. The distinguisher returns the square branch if recovery yields a nonzero payload. Lean proves it wins on $1377$ out of $1458$ equiprobable draws for every fixed public mask, giving success probability $17/18$. The proof reduces the count to the secret and branch because recovery holds for both independently drawn errors. Separately, finite enumeration showed that a membership test for the real difference support accepts $125/961$ of uniform ring differences and all real differences. [Lean challenge and exact count](../Mollu/MaskGame.lean)

With $q=31$ and $B=7$, enumerate all 729 secret and error-vector triples for mask $a=5+3X$ in $(\mathbb Z/31)[X]/(X^2+1)$. The symbolic cancellation applies for every mask. The recovered square takes five values. One witness with $s=1-X$, $e_0=1-X$, $e_1=-1+X$ gives rows $-7-X$ and $-9-11X$ and payload $-2X$. In this witness the opposite root's predicted first row needs residual $-15+3X$, outside the error bound. General square-root recovery depends on the ring and the secret distribution. [Executable finite model](../experiments/finite.py), [Exact evidence](../benchmarks/exact-batch-001.json)

## Decision and limitations

Reject shared-mask compression for the modeled rows. It saves a public mask at the cost of a structural distinction and, under the stated inequalities, exact payload recovery. Independent masks introduce a term $-(a_1-a_0)s$ into the difference. The cancellation analysis concerns the identical-mask distribution. IND-CPA for encryption, KDM with independently sampled rows, multi-user attacks, and approximate decryption exposure remain distinct. A future seeded construction must specify domain separation and the complete joint law, with an explicit security reduction or clearly registered assumptions. [Independent review](reviews/batch-001.md), [Li–Micciancio](https://eprint.iacr.org/2020/1533)
