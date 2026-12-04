# Batch 296 · The fixed-branch bypass needs a changing slope

A single global linear T1 bypass before the double angles
cannot separate the witnessed pairs while using the original
cosine branches. Four collisions need alternating coefficient
signs as the stored T2 word increases. A polynomial coefficient
in the stored word would need degree at least three in this
model. No encrypted schedule or measured cost follows.
[Frozen preflight](296-preangle-bypass-spec.md) ·
[Exact receipt](../../benchmarks/batch-296-preangle-bypass.json) ·
[Independent review](../reviews/batch-296-independent.md)

Let w be the signed first stored power and t be the original
encoded input. Allow arbitrary a(w) in the candidate's cosine
output $y=a(w)+b(w)t$. Fix the original Chebyshev branch
$J_j=[\cos((j+1)\pi/8),\cos(j\pi/8)]$, and require both
outputs of a pair to stay in its branch and have their T8
images in the F40 interval.

On branch interiors $T_8'(\cos\theta)=8\sin(8\theta)/\sin\theta$
has sign $(-1)^j$. Directed interval Horner evaluation bounds
the F40 derivative above by a number less than −0.697 on all
1,024 closed segments covering the chart. The full suffix
therefore decreases in even branches and increases in odd
branches. The clear output strictly decreases across each pair,
with a gap greater than twice the accepted error. Within a
collision the additive a(w) cancels and t increases. Thus b(w)
must be positive in an even branch and negative in an odd one.

| Stored T2 word | Carry | Branch | Required sign |
| ---: | ---: | ---: | --- |
| −3237679 | 0 | 0 | + |
| −3232053 | 1 | 1 | − |
| −3203302 | −1 | 2 | + |
| −3186419 | 2 | 3 | − |

The intervals between successive words are disjoint. By
the intermediate value theorem a polynomial b has at least
one distinct zero in each, hence needs degree at least three.
This is a necessary condition. A branch change, a bypass
after folding, or an additional input to b evade this argument.
The result neither proves sufficiency of a cubic weight nor
bounds how many native multiplications it must use.

Screen a cubic coefficient against the unchanged target and
branch labels. For each public fixture, invert the strictly
monotone suffix to obtain a cosine interval. The candidate
coefficients enter its two inequalities linearly. Require a
feasible held-out chart and price alignment, integer encodings
and ciphertext products before a native test.

```sh
python3.12 -B -m experiments.stories_b296_preangle_bypass --verify
```
