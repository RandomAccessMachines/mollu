# Batch 292 · A repeated divide needs the integer lift

A phase-only transform given x modulo dM cannot recover
the exact rounded x/d² modulo M across the complete lift
domain when M ≥ d ≥ 2. Each fixed original residue has
d lifts with d distinct answers. The lift index supplies
a sufficient sidecar. For the B291 parameters, a
fixed-width scalar sidecar for this unrestricted model
would require at least 27 bits. These are arithmetic and
information requirements within the phase-only model.
[Frozen specification](292-repeated-drop-spec.md) ·
[Lean proofs](../../Mollu/RepeatedDrop.lean) ·
[Exact finite receipt](../../benchmarks/batch-292-repeated-drop.json)

## Rounded lift differences

Write D = d², S = dM and r(x) = ⌊(x+⌊D/2⌋)/D⌋.
For a fixed c and 0 ≤ i < j < d, the shifted numerator
increases by (j−i)S. Its lower bound is D because M ≥ d.
Its upper bound is (M−1)D because (j−i) ≤ d−1 and
(d−1)S ≤ (M−1)D. Adding an integer multiple of D
shifts the quotient by precisely that multiple.
Monotonicity thus gives 1 ≤ r(c+jS)−r(c+iS) ≤ M−1.
Reduction modulo M cannot identify two such values.

For 0 ≤ x < dS, Euclidean division gives the unique
pair c = x mod S and j = ⌊x/S⌋ with 0 ≤ c < S and
0 ≤ j < d. The Lean statements check the strict gap,
injectivity over lift indices and this decomposition.
If a deterministic decoder receives only c and a sidecar
label, two lifts with different required answers must have
different labels. The d-way requirement is per fixed c,
so it also holds when the label assignment depends on c.
This does not establish an independent bit cost for each
coefficient of a correlated ring phase.

A separate circular spacing observation uses the identity
r(c+dS) = r(c)+M. Each consecutive increment, including
the wrap, is at least ⌊M/d⌋ by comparison of the
numerator shift S to ⌊M/d⌋D. Disjoint output balls give
the same d-way requirement for a phase-only circular
tolerance strictly below ⌊M/d⌋/2 in these integer output
units. This optional consequence is outside the Lean
statement. The exact finite oracle checks the spacing.

## B291 connection and component witness

Here d is the first prime being dropped, q13 = 86,867,969,
and M is the exact product of q0 through q12. The
certificate checks M ≥ d and the integer width conditions
on the pinned B291 geometry. In the stock Chebyshev power
schedule, the first q13 rescale normalizes the scale of T2
from F² to F²/d. Keeping the first square unscaled and
squaring it for T4 would give F⁴ rather than F⁴/d².
The omitted division is therefore squared in the scale
comparison. A proposed fused exact drop at the old phase
modulus would ask for d² division with only one d limb.
The theorem refutes a complete-domain exact **phase-only**
implementation of that request. The stock two-stage
rounding and a fused exact divide can themselves differ.
[B291 precision bottleneck](291-compact-factor.md)

For d = 17 and M = 97, the centered component pairs
(824,824) and (−1,0) have the same physical phase modulo
1649 when the affine secret is one. Their componentwise
rounded outputs modulo 97 are 6 and 0, respectively,
because the centered components need not add to the
centered representative of the phase. This scalar
witness keeps an integer phase quotient separate from
rescaling ciphertext body and mask representatives.
It does not assert any security or correctness failure
for a native ciphertext-aware rescale. Known phase lifts,
additional ciphertext information, different scaling
placement and alternative approximation contracts
remain outside the exact obstruction.

## Verification

Python 3.12.12 checked 246 parameter pairs, 30,289
residues and 268,709 complete lifts in the frozen small
roster. The large B291 check instantiates the proved
premises without enumerating its lift classes. Local
Lean 4.29.1 on macOS arm64 elaborated the isolated module
under the existing CPU scheduler and cached Mathlib.
Each of the three theorem axiom checks printed
`propext`, `Classical.choice` and `Quot.sound`.
No new module import, Go run, hosted check or independent
kernel run was made by the author of this batch.

```sh
python3.12 -B -m experiments.stories_b292_repeated_drop --verify
source tools/lean-env.sh
lake env lean Mollu/RepeatedDrop.lean
```
