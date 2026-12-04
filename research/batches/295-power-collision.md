# Batch 295 · Two chart inputs share the stored first power

The existing F24 first-power boundary maps two distinct
constant inputs to the same signed T2 word. Their target
gap is larger than twice the terminal tolerance. No
deterministic decoder that receives only this word and its
derivatives can meet the gate on both inputs. Refitting the
existing factors alone cannot resolve this witness.
[Frozen finite search](295-power-collision-spec.md) ·
[Exact witness](../../benchmarks/batch-295-power-collision.json) ·
[Independent review](../reviews/batch-295-independent.md)

## Exact collision

Use carry 0 and energies −1 and −8191/8192 on the actual
B281 paid chart carried into the B282 scalar manifest.
The exact F24 constant input words are −101945 and −101932.
The stock shift is −233017. The Chebyshev square before
rounding is (2(t-233017)^2-2^{48}).
Centered division by 86867969 yields −3237679 in both
cases. Their two remainders are 21376183 and 3958497.
Both lie strictly within the centered interval, so the
midpoint convention cannot explain the collision.

The real target values are `sqrt(32)` and
`sqrt(524288/16391)`. Directed integer square-root brackets
put their gap above 0.001207. The complex triangle
inequality forces absolute error above 0.0006035 for at
least one input of a common-output decoder. The allowed
error was 0.0005. Lean verifies the two rounded words
and the strict complex error conclusion for any function
of that word. The proof takes the encoded words as given.
[Frozen theorem statements](295-power-collision-theorems.md) ·
[Lean module](../../Mollu/FirstPowerCollision.lean)

The exact oracle also tests a separate error model.
The midpoint of the two ideal T2 values can be presented
by either input with an absolute perturbation below
2.962e-8, inside a local allowance of 2^-24. This does
not claim that these particular errors arise in one
encrypted implementation. The point is that a scalar
error envelope with this freedom cannot establish
that any T2-only successor separates the pair.

## Backend correspondence

On the pinned Lattigo v6.2.0 parameters, the Go test fills
all 32 logical slots with each of the two public inputs.
It checks every active coefficient and component after
encoding, the shift, the square with its constant, and
the native Q13 rescale. The two Q12 states agree bitwise,
including their representation metadata. Both have a
zero mask and zero quadratic component. This test uses
`MulNew` and checks the resulting degree-two layout.
It introduces no secret, encryption, relinearization
key or timing claim. A degree-one stock `MulRelin`
execution is outside this test.

Access to the original T1, an independently preserved
feature, or a change to the first rounding can avoid
this obstruction. The result does not exclude other
polynomial layouts, improve fresh ciphertext precision
or establish uniform correctness for any refresh.
The next test should preserve one source degree of
freedom that separates this pair, before another fit
conditioned on a single stored T2.

```sh
python3.12 -B -m experiments.stories_b295_power_collision --verify
GOMAXPROCS=2 go -C experiments/quantized test -count=1 -run '^TestBatch295PowerCollision$'
```
