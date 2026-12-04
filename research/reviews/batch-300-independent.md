# Independent review · B300 first-drop capacity

The exact frozen state lacks capacity for all 64 targets at every offset in the declared unit interval and each integer gain from one through four. I reviewed `3bd97a5b7be25dff38bb5b6a913400b09dd59282` against the statement and model frozen at `f65267e95ba7cd5c1ecdd71ca00d5c11c4429340`. [Frozen contract](../batches/300-offset-capacity-spec.md) · [Exact receipt](../../benchmarks/batch-300-offset-capacity.json)

## Independent chart and capacity calculation

I reconstructed the paid amplitude from rational inputs and matched both the B282 and B295 archives. Writing the 64 targets as `(5656800 − 1001j)/10^6` gives exact neighboring separation `0.001001`. Solving the squared target equation gives the endpoint energies `−49998767/49999041` and `−31087006089503/31289893625169`, both within the admitted real chart. Every target is positive, so its energy maps to the intended positive square root. The strict pairwise separation exceeds twice the absolute accuracy gate.

For any public \(p\in[0,1]\), the quantity \(p-ae_0\) lies strictly between 0 and \(3/2\). Its nearest carry is 0 or 1, including either way of resolving the interior midpoint. Use that carry for the entire roster. Before rounding the shifted magnitude is bounded by \((F/18)(1/2+a(e_{63}-e_0))\). Each of the two separate rounding errors is at most one half of a word. For the diameter the common rounded shift cancels, and the two remaining input roundings contribute at most one word. The exact positive upper bounds before integer ceilings are approximately `466695.242084` and `661.464306`. Their ceilings reproduce \(H=466696\) and \(D=662\). This computation covers the full declared interval without requiring the integer encoder to be periodic under translations of p and the carry.

After the public gain and square, \(16HD=4{,}943{,}244{,}032=56d+78{,}637{,}768\) for \(d=86{,}867{,}969\). The extra unit in the quotient diameter gives span at most 57 and at most 58 integer states. I checked the two centered modulus inequalities directly from the Q product. For an alphabet of at least 64 states, the general count requires \(4mHD/d\ge62\). This gives the necessary first scale `272678883688448/19309547` and necessary multiplier over the B291 first scale `2692907039/617905504`. An integer multiplier therefore needs to be at least five. Accuracy at that multiplier is a separate question. [Capacity calculation](../../experiments/stories_b300_offset_capacity.py)

## Theorems and scope

`rounded_square_diameter` handles the shifted Euclidean quotient for positive divisor and nonnegative gain, using the common bias cancellation and explicit input-radius and diameter assumptions. The realized divisor is odd, so nearest integer ties are absent at this stage. `separated_decoder_capacity` first shows that two equal words would violate the separated complex target contract, and then translates the finite word image by its minimum to bound its cardinality. The concrete all-offset bounds and target separation are the rational argument above. Fixing the public offset and gain gives the single deterministic decoder used by the theorem.

As a sensitivity check, if the shifted scalar words were each perturbed by at most 29 integer units under the same observation model, \(H+29\) and \(D+58\) would still give an upper capacity of 63. This statement grants a bounded scalar perturbation and says nothing about its frequency or whether real masked ciphertext executions have that form. The frozen result also leaves the joint reachability of these energies in an encrypted producer and the effect of a second retained state open. [Lean source](../../Mollu/FirstDropCapacity.lean)

## Verification

The Python replay passed with site packages disabled on Python 3.12.12 and macOS arm64. I independently ran the isolated Lean source with Lean 4.29.1, then printed both theorem axiom inventories in a scratch copy. The only dependencies in each were `propext`, `Classical.choice` and `Quot.sound`. This was a focused kernel run. The receipt SHA-256 is `3fae9a1be36e0b6a1334595c8c2ceef8b27a6bec136e1fa4adb3cbaf2020664c`.

```sh
python3.12 -B -S -m experiments.stories_b300_offset_capacity --verify
source tools/lean-env.sh
lake env lean .check/worktrees/b300-offset-capacity/Mollu/FirstDropCapacity.lean
```
