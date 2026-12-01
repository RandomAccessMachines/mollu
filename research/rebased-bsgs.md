# Public origin changes for baby-step giant-step

## Abstract

A fixed public diagonal map can use a different rotation origin in each of the baby and giant roles. Opposite translations preserve semantics. Before choosing evaluation keys, the scheduler can price distinct missing offsets against a declared public key inventory. An exact finite witness uses three rotations and the existing keys where the best canonical-width plan uses four rotations and two new keys.

## Construction and Lean theorems

For a cyclic group $G=\mathbb Z/n$ and each active offset $k$, fix one representation $k=b(k)+g(k)$. Replace it by $(b(k)+\delta,g(k)-\delta)$. Regroup the diagonal masks by the new giant step and pre-shift each mask by its negative. The sum remains $k$ and Lean proves the grouped computation equals direct evaluation for arbitrary public masks and slot values. [Lean operation identity](../Mollu/Diagonal.lean)

Let $B,H$ be the distinct baby and giant sets before translation and let $K$ be the known key set including 0. The rotations for $\delta$ are
$$
|B|+|H|-\mathbf{1}[-\delta\in B]-\mathbf{1}[\delta\in H].
$$
Known-key hits are counted separately for each role. For $U=B+\delta$ and $V=H-\delta$, the fresh key count is
$$
|(U\cup V)\setminus K|=
|U|+|V|-|U\cap K|-|V\cap K|-|(U\cap V)\setminus K|.
$$
Lean proves the cardinality identity. The finite scheduler computes hits through shifts $k_{\rm known}-b$ and $g-k_{\rm known}$. Shared keys solve $2\delta=g-b$ modulo $n$ and are counted once per role overlap when outside $K$. Both solutions are considered for even $n$ when they exist, and $n=1$ has a single origin. [Lean key count](../Mollu/Diagonal.lean), [Exact planner](../experiments/finite.py)

## Cost and counterexamples

The current scheduler enumerates power-of-two widths. Within each width, the minimum rotation origins are $(-B)\cap H$ if that intersection is nonempty, and otherwise $(-B)\cup H$ for nonempty support. Ties minimize fresh key count and then use the smaller width and shift. The prefix key inventory is an explicit input. One giant step may consume a key already used in the baby stage.

For $m$ offsets and expected constant-time set access, building and scoring one width costs $O(1+m+|K|+(|B|+|H|)|K|+|B||H|)$ operations and $O(1+m+|K|)$ reference storage, excluding output. Keeping candidate shifts sparse avoids a full origin scan. This cost can exceed direct scoring for dense caches or a single candidate. The separate axes of rotations and added key bytes matter. The rotations-first choice explores the minimum-rotation slice of the frontier. Public key sizes depend on level and decomposition, so weighted byte optimality is open.

For canonical widths $w\mid n$, $B\subseteq[0,w)$ and $H$ consists of multiples of $w$. Therefore $(-B)\cap H$ contains at most 0. When the active support contains the zero diagonal, so do both roles, making zero shift the unique rotations-first choice for every width. Otherwise at most one identity rotation can be eliminated relative to an optimal canonical split. This limits the potential benefit for usual DFT factors.

The 16-slot exact example uses offsets $\{5,6,9,10\}$ and existing rotation keys $\{1,5,9\}$. Width 4 and $\delta=-1$ yield baby keys $\{1\}$, giant keys $\{5,9\}$, and the same modular vector as ungrouped evaluation. Over the allowed widths the canonical minimum is four rotations with two new keys. Two rotations cannot cover these four offsets. Reaching four sums with two rotations would require one nonzero offset in each role and both identities, forcing an active sum of zero under full occupancy. The bound applies to one-layer two-role schedules. [Exact fixtures](../benchmarks/exact-batch-001.json), [Regression tests](../experiments/test_finite.py)

## Prior art, security and review

Lattigo and Poulpy use canonical BSGS width splits. ARK moves rotations between DFT stages and chains rotations to reuse keys. Joo et al. optimize rotation paths, modulus levels and key sets for neural networks. The single-layer opposite translation and cache-aware objective remain provisionally a scheduling variation. [Lattigo](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go), [Poulpy](https://github.com/poulpy-fhe/poulpy/blob/main/docs/spec/lt_bsgs.md), [ARK](https://arxiv.org/html/2205.00922#S4.SS1), [Joo et al.](https://doi.org/10.3390/s25144320)

The exact proofs and independent enumeration justify keeping the idea as a restricted candidate. Use of an already-published key inventory can avoid new exposure in the given public-key game. If the inventory changes, so does the game's key exposure. The Python histogram is differentially tested. Formal refinement, encrypted roundoff, comparison with compositional key paths, latency, and practical key savings remain open. [Independent review](reviews/batch-001.md), [Agenda](agenda.md)
