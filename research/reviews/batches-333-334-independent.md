# Independent review of B333 and B334

## B333 · Value-Gram reuse

Reviewed `66a646c` and `1b20117`. I independently squared the integer F13 differences in each of the eight columns and reconstructed the F46 residual and F92 energy on every pinned row. All 32 Gram diagonals agree with the receipt. All 32 sorted diagonal multisets are also distinct, so allowing a head permutation in addition to independent head signs still gives no repeated value cache on this fixture. Signs preserve the diagonal, and permutations only reorder it. This is a statement about the archived D matrices. A live reuse decision additionally needs an already identified shared encrypted block. [Frozen contract](../batches/333-value-gram-reuse-spec.md) · [Exact result](../../benchmarks/batch-333-value-gram-reuse.json)

The algebra keeps the query-dependent affine input `a=o+skip`. With `r=Dg+a`, the residual-based correction is `aᵀ(2r−a)`. It agrees with the directly squared residual and uses the same already-computed projection available to CKKS. The small skip witness gives 19 versus 20 when the skip is omitted. In the triangular entrywise model the 36 Gram entries cost `64·36=2304` product lanes to prepare. A query uses `36+36+64=136` lanes against the incumbent's 64. Free affine correction still costs 72. Granting both affine correction and gain monomials gives 36 per query. At 82 queries the candidate is still eight lanes more expensive, and at 83 it is 20 lanes cheaper, with all queries on one unchanged block.

The B263 2,048-slot control fits the entire residual square in one product. The tested Gram layout needs 1,152 quadratic slots and 2,048 affine slots in addition to the earlier gain product, giving three packed products under that slot contract. The compact symbolic alternative grants a larger final frame and still uses two successive products. I reproduced the 339,968 to 903,680 B seeded key-coefficient forecast and the additional 110,592 B Gram payload with the hypothetical extra limb. These are costs for the stated circuit and ideal routing. They are separate from B265's measured transaction and leave scope for a differently structured circuit. [B333 cost analysis](../batches/333-value-gram-reuse.md) · [Native comparison boundary](../batches/265-paired-transport.md)

## B334 · Constant phase through the feature fold

Reviewed freeze `8662bbb` and the proof statement freeze `b72b3d3`, proof `8bcd650`, and final-phase revisions `1e9dfa8` and `844c4c2`. An odd Galois exponent is a unit modulo N. Of the monomial indices `0≤i<N`, only zero maps to index zero, and it maps with positive sign. This gives the invariant reading that the Lean `read_fold` assumes. My independent signed enumeration checked all 2,048 head-invariant monomials and the 32 retained coordinates. The head generator's square acts by sign on odd indices. On the even indices the generator fixes precisely the indices divisible by four. The six feature shifts give 64 distinct representatives of that head subgroup, yielding the tested factor-64 projection on the invariant space. [Frozen proof](../batches/334-final-projection-proof-spec.md) · [Lean source](../../experiments/ReferenceFeatureFoldConstant.lean)

For the t-scaled centered quotient, increasing the high lift by `q·d·k` leaves the remainder modulo `d` unchanged and moves the quotient by `q·k`. The proof assumes the two exact quotient equations and `d≠0`. With odd positive `d`, centering is sign-equivariant, so it also commutes with the model's signed coefficient permutations. I checked the wrapped integer example at `T=13`, `d=17`, `q=97`: two high-modulus periods change the quotient from 164 to −30. The Lean theorem checks the congruence. Quotient existence and the concrete phase conventions enter through the executable model. [Quotient proof](../batches/334-final-projection-proof.md)

The final-only discriminator agrees with the earlier independent B332 replay. Of the 7,543 greedy profiles with correct parents, every one has a nonzero constant-phase obstruction modulo T in both final orders. The complete decode of three selected profiles in the main receipt also fails. These results use the fixture's exact F40 output contract, fixed selected primes, and zero masks and switch errors. An encrypted execution, a probabilistic bound, and a timing or security comparison remain separate questions. [Final-only receipt](../../benchmarks/batch-334-final-projection.json) · [Independent B332 certificate](batch-332-independent.md)

Both exact Python 3.12.12 replays passed on Darwin ARM64 under the CPU allocator. The standalone Lean replay passed. Its axiom output was `[propext]` for `read_fold` and `[propext, Quot.sound]` for `lower_modEq`.

```sh
python3.12 -B -S -m experiments.stories_b333_value_gram_reuse --verify
python3.12 -B -S -m experiments.stories_b334_final_projection --verify
source tools/lean-env.sh
lake env lean experiments/ReferenceFeatureFoldConstant.lean
```
