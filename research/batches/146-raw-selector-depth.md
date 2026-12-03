# Batch 146 raw-scalar selector depth

Frozen 2026-12-03 at `88b590e9a2ea48dadcecbb78a74c1d078ce7529f`. The [Batch 144 scan](../../benchmarks/batch-144-bin-local-affine-grid.json) records nominal bins between −145 and 146 and plaintext modulus 95,813,633. The ingress contract studied here admits every integer address between 111 and 402, inclusive, after adding 256 to the bin. The interval contract includes any intervening addresses even if a particular workload never produces them.

## Frozen theorem targets

`Circuit R` consists of an input, public constants, addition, public scalar multiplication, and binary multiplication. The first four operations contribute no multiplicative depth. Addition takes the maximum of the operand depths. A binary multiplication takes that maximum plus one. `polynomial` recursively interprets these constructors in `Polynomial R` with the raw input interpreted as `X`.

1. `Mollu.RawSelectorDepth.Circuit.natDegree_polynomial_le` states that for any semiring `R` and `c : Circuit R`, the polynomial has natural degree at most `2 ^ c.depth`.
2. `Mollu.RawSelectorDepth.Circuit.depth_ge_nine_of_roots` takes a circuit over a field, a finite set `roots` of cardinality strictly greater than 256, a hypothesis that the polynomial is zero on that set, and a point where the polynomial evaluates to a nonzero value. It concludes `9 ≤ c.depth`.
3. `Mollu.RawSelectorDepth.Circuit.b144_high_selector_depth` takes a circuit over `ZMod 95_813_633` with a `Fact (Nat.Prime 95_813_633)` instance. For every natural `a` with `111 ≤ a` and `a ≤ 402`, assume `c.polynomial.eval (a : ZMod 95_813_633) = if 112 ≤ a ∧ a ≤ 127 then 1 else 0`. The conclusion is `9 ≤ c.depth`. The 276 off-row addresses must be counted and shown distinct in the field, with 112 providing a nonzero witness. The manifest's primality check supplies the named field premise outside the theorem.

## Scope

After specialization of other independent inputs to fixed constants, each output coordinate of a packed arithmetic circuit has this syntax if its varying input coordinates are copies or public affine maps of the same raw field element. Keep every admitted address valid under that specialization. A public rotation permutes the coordinate expressions, a public linear map forms sums with public scalar multipliers, and a slotwise product multiplies the expressions. Unfolding shared expressions preserves multiplicative depth. The statement concerns exact high-row selectors on the entire interval. The observed minimum and maximum alone do not show that every address occurs or is necessary on a finite fixture.

Digit or one-hot ingress, ciphertext inputs containing nonlinear functions of the address, non-arithmetic lookup or digit extraction during bootstrapping, and approximate selectors fall outside this circuit model. The depth bound concerns one intermediate selector and does not establish the same bound for every possible circuit computing the final attention output. It gives neither a key-switch count nor a latency prediction.

Tree-based batched lookup develops encrypted comparison and selector mechanisms with different input and operation requirements. CHIMERA supplies a precedent for changing the encryption representation at a circuit boundary. [Cheon, Choe, and Park](https://eprint.iacr.org/2024/087) · [Boura, Gama, Georgieva, and Jetchev](https://eprint.iacr.org/2018/758)

## Outcome

The accepted proof derives the degree bound by induction,
applies field root counting and constructs the 276 forced
roots with distinct reductions in the B144 field. Trial
division through 9,788 supplies the explicit prime premise
externally. For the entire interval, reject producing the
exact high selector from only the raw address using eight
or fewer multiplication layers. Prior approaches using
multivariate query codes or recovering the table output
in a different basis change that premise.
[Lean module](../../Mollu/RawSelectorDepth.lean) ·
[Multivariate LUTs](https://eprint.iacr.org/2024/274) ·
[Independent-vector evaluation, v3](https://arxiv.org/abs/2606.03191v3)

Modular division also changes the original B145 right
operand. For the warmup pair `(490,505)`, head 0 and
feature 0 have `D=−231`, `H=−2` and rounded `DH/256=2`.
In the plaintext field, `462·256⁻¹` is `18,713,602`.
Across the B132 warmup and packet, substituting the field
inverse changes 15,520 of 16,896 head products and 2,049
of 2,112 aggregate feature residues. This follows from
the rounding remainder in `[−128,128]`. A nonzero
remainder cannot vanish in the B144 field.

A synthetic boundary pair `word ∈ {−1,0}` has the same
rounded gap `G=0`, but different nominal bins and local
coordinates. With `D=8192` and mean zero, the two archived
weighted numerators are `−1024` and `+1024`. Knowledge of
only `G` cannot reconstruct the same exact numerator in
both cases. This witness concerns exact reconstruction.
The two approximations remain within the numerical gate.

Two proposals follow from these failures. Keeping alternate
precision on the two affine terms can eliminate the need
for rounded `DH/256`. A prepared selector may also pack
more than one private coordinate per ciphertext. Neither
proposal supplies a selector from an encrypted QK result.
[Exact receipt](../../benchmarks/batch-146-raw-selector-obstruction.json) ·
[Replay](../../experiments/stories_raw_selector_depth.py) ·
[Independent review](../reviews/batch-146-independent.md)

```sh
python3 -B -m experiments.stories_raw_selector_depth
```
