# Batch 191 · Recover the guarded bit in the wide value field

Freeze 2026-12-04 KST from Mollu `ba95672`. Use B190's 35-bit
signed preparation unchanged. Test the least significant bit
of the retained high word. Align it by reduction modulo
$2^{19}$. Compare exact reduction to ordinary per-component
nearest-even modulus switching followed by a fixed
negacyclic half-table. The target is B168's cut, with
64,493,158 serialized key bytes and 206.968 ms diagnostic
median for the complete weighted projection.
[B190 interface](190-affine-address.md) ·
[B168](168-shared-weighted.md)

Test the two B190 same-secret pairs on the 32,768-cell
rotation grid of degree 16,384. Use the original 35-bit
public bodies and masked terms, with the nonzero selected
positions in separate three-choice blocks. A fourth
encrypted zero bit with one nonzero public term serves
as the evaluator control. Place returned bits into the
query-major head slots 178, 226, 1, 49. All other
slots must decode to zero. Try prefixes Q0 and Q1 of
the earlier wide field benchmark, with one aligned
auxiliary prime and the exact field t=70368744570881.
Record every outcome on two fresh independent wide
keys and test levels.

Use a coefficient-encoded BGV accumulator
$F(X)=1+X+⋯+X^{N−1}$ and rotate by the negative
of the switched phase. For each selected public
mask word, apply a CMux using raw RGSW encryption
of its binary coefficient. Only the issuing harness
and final checker see these secrets. Trace coefficient
zero under the same wide-field key. Convert the sign
to a bit by subtracting from one and using the
field scale tag two. Use explicit disjoint plaintext
selectors to pack into the four declared slots. The
signed coefficient, traced constant and packed bits
each have exact decode gates. Preserve full serialized
key receipts and raw conditional phase replay. This
diagnostic deliberately uses a sparse publicly known
mask. Project complete 687-entry bank cost separately
and charge slot conversion. The low-level diagnostic
does not establish the six-layer value continuation.

Before interpreting the sparse native test, seek
same-secret and same-public-mask counterexamples to
ordinary summed-cell rotation on every refinement
up to the largest fully split ring under t. For both
obstructions require the exact guarded phases of two
B190 cases with disjoint required gain bands. One
variant must hold the short secret fixed. Another must
hold the entire public input fixed and allow two legal
short secrets. Check both the arithmetic shifts and
any proposed common body offset. Scope a failure to
the claimed rounded-sum interface. Other retentions
of public coordinates, independent encrypted state,
or other preprocessing remain separate.

Block-binary CMux and RGSW half-table evaluation are
established prior art. The experiment asks whether
their specific native-wide return and plain rounding
fit this workload, with the complete bank charged.
[Block-binary TFHE](https://eprint.iacr.org/2023/958) ·
[Torus discretization](https://eprint.iacr.org/2023/402) ·
[Lattigo RGSW](https://github.com/tuneinsight/lattigo/tree/v6.2.0/core/rgsw)
