# Batch 056 match the blocked polynomial operators

Freeze the same degree-eight Stories260K block, B054 fixture,
complex step `1/64`, seven-prime signed ordered Q prefix and
auxiliary P52 before collecting fresh encrypted runs. Reuse the
B054 warmup and paired 32-query rows. This keeps the accepted
model and ciphertext output gates fixed across arithmetic
schedules, with fresh key blocks on the previously released
fixture.

| Arm | Activation | Real extraction |
| --- | --- | --- |
| F | Blocked degree-eight real gate, then multiply by U | Early packed branch conjugation |
| E | Generic degree-nine complex antiderivative | Late conjugation and scaled imaginary projection |
| E′ | Blocked degree-nine complex antiderivative | Same late extraction |

For the normalized gate let `P(t)=a0+a1 t+a2 t²+a4 t⁴+a6 t⁶+a8 t⁸`.
At `z=t+iεU`, the antiderivative has odd part `z R(z²)`, with
`R(s)=a0+(a2/3)s+(a4/5)s²+(a6/7)s³+(a8/9)s⁴`. Its even quadratic
term is `(a1/2)z²`. An arbitrary real constant disappears in the
real down map followed by imaginary projection.

Reuse the degree-eight exact-leading scale policy. Set S to the
rescaled square of z and retain the unrescaled square of S in
two branches. Rescale one directly to T. In the other, give the
leading term the scale `Scale(S²)/|a8/9|` and its correct sign,
align the `(a6/7)S` term by a nearest-even integer scalar, and
rescale to obtain `G=(a6/7)S+(a8/9)T`. Form `T*G`, align and
add the lower terms before its rescale, then multiply the
rescaled sum by z. Align `(a1/2)S` to that last product's
unrescaled scale and add. The last rescale leaves the same active
level as F and E. Prepare W2 at the resulting scale so the
degree-one real output still has level zero and scale `2^34`.
Use public binary64 coefficients from the fixed Chebyshev gate
and never select alignment scalars from encrypted inputs.

Both blocked activations use four ciphertext multiplications,
five rescale calls and four critical multiplication levels.
Degrees nine in the exact real and complex polynomial DAGs
require depth at least four under ordinary degree-one inputs and
addition, scalar multiplication and binary ciphertext
multiplication. This is an arithmetic comparison at fixed
approximation, independent of plaintext or ciphertext accuracy.
[Sparse blocked polynomial precedent](https://doi.org/10.1137/0202007)

First require the small check and all calibration and held-out
rows to pass the existing `5e-4` absolute backend bound, 0.05
aggregate relative error and 0.15 worst-row relative error. If
the new arm fails, preserve the evidence and stop its timing.
Compare the qualified arms by end-to-end timing as in B054.
The primary contrast is E′/F and the matched-input ablation is
E′/E. Use four independent blocks with execution orders
`F E E′`, `E′ E F`, `E F E′`, `E′ F E`, one disjoint
warmup and two timed requests per arm and block. The continued
criterion is at least 5% lower paired median time and a favorable
median in every block, along with a material saving and equal
or lower key and wire bytes. A timing run on the shared host
remains diagnostic without independent binding to an eligible
CPU reservation.
