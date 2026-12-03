# Batch 231 · Smaller donor tables at the original address pitch

Seven of the eight heads admit smaller logical donor tables on the original B201 guarded input sets. The selected schedule needs 136 physical strand positions per query instead of 256, a **46.875% reduction** in the modeled donor work. It preserves both exact selected gain words without changing the public rounding. It leaves the largest head at degree 16,384 and establishes no native speed or memory result. [Frozen screen](231-retained-pitch-donor-spec.md) · [Exact receipt](../../benchmarks/batch-231-retained-pitch-donor.json)

## Exact address and alias checks

Use the original 32,768-cell grid. If `u` is the rounded public body and `a_i` are the rounded signed mask words, define the original address by `v=u+Σ_i a_i s_i (mod 32768)`. Every tested power-of-two degree `n` satisfies `2n∣32768`, so the address at the smaller model is `v mod 2n`. The same result comes from reducing the already rounded public words before summing. The replay checks this reduction with signed public words, a legal synthetic binary support over 687 coordinates and boundary bodies. The pitch and original input guard stay fixed. [B220 rotor](220-protected-carrier.md)

For each head, build a new table in `Z[Y]/(Y^n+1)`. At `a mod n` place the desired high/fine pair multiplied by `(-1)^floor(a/n)`. Coefficient zero after `Y^(−a)` then has the intended signed word pair. Two admitted addresses can use the same coefficient exactly when their sign-adjusted target pairs agree. This covers equal addresses and antipodes. The construction treats integer pairs first. Centering each pair separately in any of the seven realized B220/B221 fields gives the same least degree. Reusing the old encrypted state would require a different primitive. When `n` is a proper dyadic divisor of 16,384, the original defining relation `Y^16384+1` has image `2` in the smaller negacyclic ring, obstructing the odd-modulus quotient map. [Exact high/fine codes](201-weighted-return.md) · [Centered receiver fields](221-split-residual.md)

| Head | Admitted signed cells | Least logical degree | Strands at physical degree 512 | First conflict at the immediately smaller degree |
|---:|---:|---:|---:|---|
| 0 | 2,668 | 8,192 | 16 | −3,045 and 1,051 |
| 1 | 2,130 | 4,096 | 8 | −2,049 and −1 |
| 2 | 2,901 | 16,384 | 32 | −7,833 and 359 |
| 3 | 2,212 | 8,192 | 16 | −3,418 and 678 |
| 4 | 2,207 | 8,192 | 16 | −375 and 3,721 |
| 5 | 2,427 | 8,192 | 16 | −1,042 and 3,054 |
| 6 | 2,425 | 8,192 | 16 | −314 and 3,782 |
| 7 | 2,345 | 8,192 | 16 | −2,709 and 1,387 |

The head-two addresses −7,833 and 359 coincide modulo 8,192. They force incompatible signed coefficients `(65,536,−1,949)` and `(22,079,−15,987)`. The receipt identifies their admitting `(382,86)` and `(452,436)` input pairs, exact F40 gap words and guard intervals. It keeps a concrete conflict for every failed raw head/degree trial and the last rejected degree for each centered-field control. All 19,315 head-indexed cells, including inputs from the disjoint warmup, enter the screen. Outside this finite public domain the new tables have no demonstrated accuracy.

## Work boundary and decision

For 32 queries and 687 public selector coordinates, the B220 full-nonzero model spends `32·687·256=5,627,904` physical external products in the donor. The candidate spends `32·687·136=2,989,824` in that same model. An evaluator may skip public zero words, and some more words may become zero after exponent reduction. The calculation gives neither the actual operation count on fresh encrypted inputs nor a latency estimate. The maximum physical working set in one head still has 32 strands. Compatibility of the unchanged physical key shape, actual loaded material and buffers needs a native check. B168 remains the complete incumbent at 64,493,158 serialized key bytes and 206.968 ms diagnostic CPU. [B220 execution scope](220-protected-carrier.md) · [B168 complete comparator](168-shared-weighted.md)

B201 places several outputs at different offsets of one logical table. B231 uses the signed aliases of the two existing chart words to reduce the state size at a fixed input pitch. B224 changes a subsequent signed P-limb carry lookup. B229 asks whether independent inputs share a packed rotor. B231 keeps independent head inputs and changes only their logical degree. The underlying extended blind rotation and table operations are established. The finite guarded sizing result gives a specific native comparison for this workload. [Lee and Yoon, extended TFHE bootstrapping](https://eprint.iacr.org/2023/402) · [B201 placements](201-weighted-return.md) · [B224 carry](224-signed-carry-lookup.md) · [B229 packed selector](229-packed-selector.md)

LUTune folds activation tables by intersecting allowed outputs under Concrete ML's approximate rounding rule after changing input precision. B231 keeps every pre-rounded address word and requires exact equality of both signed code words whenever inputs collide. Descent-PBS pays the wide module rank in its first rotation, repacks into the base ring with a functional key switch and continues with refinements. It offers a different priced comparison for the head-two case, where this exact chart still requires the original degree. A comparison would charge the first rotation, descent, refinement and conversion to the current receiver. [LUTune §3.2](https://opencryptology.org/2026/3037/versions/20261128T180959Z.pdf#page=4) · [Descent-PBS §§3–4](https://opencryptology.org/2026/2616/versions/20261111T093947Z.pdf#page=8)

The next test should use the available head-one donor fixture at logical degrees 4,096 and 16,384 with one unchanged rounded public sample and identical compatible realized physical selector rows. Compare the selected field phase, row error before and after the public filter, and the native carry/return guard. This is the largest exact reduction in the catalog and tests whether the saved strand work survives the same encrypted interface. B231 executed only exact Python on CPython 3.12.10, macOS ARM64, under an ordinary one-CPU allocation. No key generation, native timing or security estimate is claimed.

```sh
python3.12 -B -m experiments.retained_pitch_donor --verify
```
