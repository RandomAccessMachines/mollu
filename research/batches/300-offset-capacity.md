# Batch 300 · Public offsets cannot buy enough first-drop states

At the B291 first divisor, every public offset in one
complete period leaves a collision that defeats the
RMS accuracy gate, even with a fourfold public gain
before dropping. The proof counts possible stored
words for an adversarial band of 64 admissible energies.
It applies to any decoder whose only input-dependent
state is that word. A fourfold gain separates the
specific B295 pair at the original offset and still
cannot serve this larger band.
[Frozen contract](300-offset-capacity-spec.md) ·
[Exact receipt](../../benchmarks/batch-300-offset-capacity.json)

## From the chart to integer capacity

Take the equally spaced positive targets in the frozen
contract. Their exact energies are obtained by inverting
(8/\sqrt{9+7e}), and a rational check confirms they lie
inside the paid chart. The gap of 0.001001 is greater
than twice 0.0005. A decoder meeting the gate must
therefore output 64 different states on the roster,
even when its outputs can be complex.

For every offset p in [0,1], choose the carry I nearest
to p−a·e₀. The exact amplitude a and first energy e₀
place I in {0,1}. All 64 energies use this same carry.
After the input encoding and the separate integer
shift, all integers t satisfy `|t| ≤ 466696`. Their
diameter is at most 662. The bound accounts for up to
one word of error from the two roundings. In a difference
of input words the public shift cancels. Independent
centered headroom checks put both the boosted square
and the rounded output inside their original Q prefixes.

For any two shifted integers x and y in the band, the
unrounded numerators differ by
(2m(x−y)(x+y)), of magnitude at most (4mHD). Adding
the same nearest rounding offset and dividing by d
bounds the integer output diameter by
`floor(4·m·H·D/d)+1`. For m≤4 and d=86,867,969 this is at
most 57, hence at most 58 possible stored values. At
least two separated targets have the same value.
Lean checks the general integer diameter and the
decoder capacity implication. Python binds H, D and
the target separation to the frozen chart.

Any successful decoder in this model consequently
requires first scale at least 14,121,454.205, or
4.358121 times the original first scale. Use the exact receipt
ratios for verification. This is a necessary scale
condition, with higher gains subject to the
downstream factor and angle gates. The sampled
offset controls only cross-check the arithmetic
and do not establish the continuum result.
[Lean proof](../../Mollu/FirstDropCapacity.lean)

The model uses transparent constants, a fixed divisor,
and one observable input-dependent word. A changed
divisor, higher scale, a retained second state or a
different modulus-reduction construction can change
the decision. No fresh masked encryption, timing,
cryptographic security or priority claim is made.
[Independent review](../reviews/batch-300-independent.md)

```sh
python3.12 -B -S -m experiments.stories_b300_offset_capacity --verify
```
