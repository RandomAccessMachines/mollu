# Restricted auxiliary-basis key reuse

A full-basis published row under target t has phase
$F P_0 g s+\eta\pmod{F Q P_0}$. Reducing to $Q P_0$ by deleting its F
limbs retains the factor F on the signal. A common public scalar x restores
all payloads in the signal subgroup only if $Q\mid Fx-1$. A row supported
on fewer Q limbs can require the congruence only on those limbs. Requiring
$x$ to invert F on all of $QP_0$ is sufficient for every row.

Lean proves $M-1\le F|x|$ for $F>1$, $M>0$ and $M\mid Fx-1$. This follows
because $Fx-1$ is a nonzero multiple of M and $|Fx-1|\le F|x|+1$. For a
fresh unscaled unit residual, all normalizing representatives have this
lower bound on their magnitude with the relevant congruence modulus M.
It forces amplification when $F<M-1$. The bound applies before any later
centered lowering by $P_0$. At $F=5,M=21,x=-4$ it is sharp. A separate
witness with $Q=7,P_0=3,F=5,x=3$ restores all signals in their subgroup
without inverting F over $QP_0$. [Frozen target](../batches/010-cross-basis-normalization.md) · [Lean proof](../../Mollu/CrossBasis.lean)

A different transformation is available while both components still have
their F residues. With centered residues $\rho_b,\rho_a$ modulo F, set
$b'=(b-\rho_b)/F$ and $a'=(a-\rho_a)/F$. Its phase under the same target is
$P_0gs+(\eta-\rho_b-\rho_a t)/F$ modulo $QP_0$. The second term is integral
coefficientwise. Its centered coefficient norm is at most
$\|\eta\|_\infty/F+(1+\|t\|_1)/2$. The scalar fixture checks all 3,465
mask/error assignments for $Q=21,P_0=11,F=5$ with one fixed source, target
and digit. This map can be a public derived key under the same target. The
derived distribution is coupled to the original row. It makes no independent
fresh-key distribution claim.

The measured dense-to-sparse bridge and sparse-to-dense return have different
target secrets and opposite source messages. Lowering one row cannot
substitute for the other. A high-basis sparse-target row introduced for this
purpose would expose a new distribution at the higher modulus. This removes
the simple sharing proposal for the actual bridge. Same-direction lowering
remains an algebraic option if a later workload already needs the original
high-basis row, and pays for its derivation and publication.
[Executable witnesses](../../experiments/cross_basis.py) · [Exact output](../../benchmarks/batch-010-cross-basis.json) · [Transcript analysis](../literature/bridge-and-decomposition.md)
