# Batch 107 modular two-token attention width

Frozen on 2026-12-03 KST at `f587356` before the persistent
finite sweep. The previous nine-pair pilot rounded projected
differences directly. This experiment rounds each unary input
separately and includes the attention mean. Use the pinned
Stories260K checkpoint, the existing eight head gaps, the Batch
097 integer cubic rows, and all 262,144 ordered token pairs and
64 output features. Keep the `5e-4` peak output gate.
[Two-token model](086-two-private-token-rank.md) · [Cubic table](097-interleaved-cubic-lookup.md) · [Passing lookup](106-raised-cubic-parameters.md)

For head `h` let `L_h(t) = W_O,h V_h(t)` on the public unary
vocabulary. Quantize to `U_h(t) = roundEven(2^w L_h(t))`.
Quantize the retained Batch 089 dyadic gap to
`G_h = roundEven(2^g gap_h)`. Keep the original high-precision
gap for the address window. Each head may independently choose
any integer address within ten steps of `floor(32 gap_h)`.
Let `a = floor(address/8)` and `c_i(a)` be the four signed
table words. The native phase lane `i` carries `2^s_i c_i(a)`
modulo `2^64` with `s = (46,46,48,50)`.

Set `F = 17 + 3g` and compute the integer cubic numerator
`C_h = Σ_i c_i(a) G_h^i 2^((3−i)g)`. The attention output at
fixed scale `2^(F+w)` has numerator
`Z = Σ_h [(U_h(prev)−U_h(cur)) C_h + 2^(F−1)(U_h(prev)+U_h(cur))]`.
The public unary tables can be composed with the plaintext
weights before evaluation when the interface supplies these
encrypted unary inputs. A continuation sharing this interface
must count their input storage and encryption or produce them
from the actual preceding encrypted intermediate.

Search gap fraction bits 7 through 11 and projected fraction
bits 10 through 15. Carry exact signed products and sums only
when the realized magnitude preconditions for 64-bit execution
hold. Record any unexecuted width. For each pair and feature
extremize over independently allowed addresses by choosing an
endpoint in each head according to the sign of its integer
projected difference. Compare with the pinned binary64 clear
attention output. Report integers as exact finite output, and
the reference comparison as numerical. Select the passing
profile with the fewest signed output bits, then fewer gap bits,
then fewer projected bits. The reference includes both mean
and contrast. Input encryption, actual address and coefficient
noise, uniform accuracy, and joint security have separate gates.

Test whether ordinary exact polynomial arithmetic on the
four original torus coefficient phases can emit the widest
fixed-scale output in the same torus word. Verify an actual
same-gap, same-value, two-address witness from the finite
model. Also check whether the first eligible one-field bridge
prime `786433` suffices for a coordinate-local residue decoder.
If two reachable numerators agree in that field and their
clear targets differ by more than twice the error allowance,
reject a decoder of that sole residue for that coordinate. The
test leaves encrypted cross-coordinate decoding and changed
representations open.

Charge the product of the actually supported, distinct
plaintext primes for signed CRT reconstruction. Exact
modular evaluation and re-encoding or rounded continuation
are separate interventions. A passing finite profile selects
inputs for an encrypted continuation test and cannot qualify
the TFHE-to-BGV bridge or the complete workload on its own.

## Outcome

The executed grid selects nine gap fraction bits and thirteen
separately rounded unary fraction bits. The widest cubic uses
45 signed bits. The complete numerator is in
`[−205681157655896164,157960238492811264]` at denominator
`2^57`, which uses **59 signed bits**. The selected peak error
against the complete binary64 reference is `4.62173439e-4`
at `(prev,cur,feature) = (432,300,20)`. The eight-bit gap
profiles miss the gate. At nine gap bits, the twelve-bit unary
profile peaks at `8.08484402e-4`; thirteen unary bits pass.
The exact scanner charged all 262,144 ordered pairs and all 64
features with every admitted row choice. Seven wide profiles
exceed the guard for the `int64` scanner. The degree, digits,
and search grid remain constraints of this result.
[Exact ranges and numeric receipt](../../benchmarks/batch-107-modular-attention-width.json)

At tokens `(0,1)`, the nominal address is −55 on head 0.
Admitted addresses −65 and −64 give the same residues for all
four noiseless torus phase inputs modulo `2^46`. With the gap
and unary state fixed, the complete output at feature 0 changes
by `−163855896512` numerator units. At 32 torus words per unit
the target difference is nonzero modulo `2^46`. This excludes
an exact polynomial in those phases returning both targets in
the required wider embedding. The frozen Lean statement proves
the general congruence implication.
[Frozen congruence statement](108-residue-lean-targets.md)

At feature 0, nominal-address outputs for `(3,438)` and
`(9,233)` give residue `569934` modulo `786433`. The complete
clear features differ by `0.014235546855` in the rounded numeric
record, wider than twice the gate. A decoder using that one
coordinate residue and common public metadata cannot pass both.
The independent check found a separate collision with a clear
difference of about 1.997. A centered exact CRT output in the
selected representation needs a product of at least
`411362315311792329`. This makes a wider carrier a prerequisite
of the frozen integer continuation.
[Independent finite and arithmetic review](../reviews/batch-107-independent.md)

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_modular_attention \
  --verify benchmarks/batch-107-modular-attention-width.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_modular_attention \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-107-modular-attention-width.json
```

The first command checks the bound source, profile records, and
integer witnesses without the model. The second recomputes the
full finite sweep from the pinned model. It compares exact fields
exactly and permits a one-picounit change of the reported numerical
peaks and collision targets. This reporting tolerance does not enter
the experiment's numerical gate or establish an analytic enclosure.
