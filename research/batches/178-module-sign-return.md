# Batch 178 · Projected module switch and protected sign return

Frozen 2026-12-03 KST against `391fdfd`, following the
[direct-table price screen](178-protected-sign-preflight.md).
Test whether projected degree reduction before the nonlinear
operation enables the two actual B173 signed witnesses within the
complete B168 serialized-key envelope of 64,493,158 bytes. Run a
second, undilated path on all 256 B154 gaps and require protected
phase accuracy after degree reduction. That path supplies input
geometry and error evidence. A sign on the two-pair chart is a
separate functional test.

Use the complete B166 encrypted Q/K dot, fused trace and low switch
at source degree 16,384 and q=2303098641060364289 with the sampled
weight-32 ternary key. Co-issue the two actual B173 witness
operands at the first two head-zero positions in one packet.
Begin with the full B154 roster and replace those two head-zero
operands in the separate sign packet. Retain the other head
operands. The protected source coefficients for the sign are 0 and
432. All issued query and key values use the B166 F20 scale.
Dilate that ciphertext by 768 in the source ring. In turns
`768(gap−4.5)/64 = 768 gap/64 − 54`. A full-turn translation
therefore uses the same residue. The two witnesses now occupy
opposite quarters of the torus. This chart is distinct from the
full-range sigmoid and must be checked for aliasing independently.

## Project at the small modulus

Let (Y=X^{16}) and write (a(X)=sum_{i=0}^{15}X^i a_i(Y))
and (s(X)=sum_{j=0}^{15}X^j s_j(Y)). The component with residue
(g) of the product is

```
sum_j a[(g−j) mod 16] s[j] Y^[g<j] .
```

The quotient ring for every component is (Y^{1024}+1=0).
Nearest-round both source ciphertext components from q to
q'=2013265921 before splitting them. The product relation holds
in the reduced ring. Encrypt each (P s_j) under the new receiver
in the reduced ring at q'P with P=1099510054913. Use a single
centered digit per mask component, share the prepared component
transforms across g=0,1,2, and accumulate before rounded division
by P. The output is one ordinary degree-one ring pair per residue,
under the same receiver. Residue g first uses the ordinary body
subsequence. The wrap branch increments the exponent of Y and
uses its negacyclic sign. The 16-row bank serves every requested
residue. Distinct residues produce separate masks.

The receiver coefficient key is the independently generated pinned
ParamsUint2 block-binary vector of length 687, zero-padded to
degree 1,024. Each block of three contributes at most one to the
weight. This padded ring key exposed in q'P, the original
weight-32 bridge, and the new related-key material have their own
security obligations. Stock TFHE parameters are only the source
of the PBS geometry here.

Use bounded ring row errors at most 20 coefficients, the actual
auxiliary-P rounding convention, and upper bound 229 on receiver
weight. The analytic absolute error added by the projected
switch in turns is at most

```
33/(2 q') + 16384 * (q'−1) * 20/(2 P q') + 230/(2 q') .
```

This combines source component rounding, row errors, and
destination rounding. Check the term-by-term coefficient identity
on an independent exact model. For the archived roster require all
256 undilated projected phases within the prior 2^-13 real gap
gate and the added error within this conditional bound. A measured
bound at the original phase is separate. For the sign require the
actual two rounded LWE addresses to remain on the correct sides
of the half-turn plateaus. Bound component rounding using 229 bits
and use a second independent GLWE key.

## Paid destination and gates

Use the existing ParamsUint2 blind-rotation evaluator, physical
degree 512, GLWE rank 3, n=687, block size 3 and one base-2^18
gadget digit. Run two stock blind rotations with one shared
ordinary BSK. Use a constant positive half-table giving signed
codes ±1 in field 17; the other half follows antiperiodicity.
Charge both calls and the target transition. Collect exact torus
coefficient-zero codes and return each GLWE to a fresh independent
rank-one degree-512 BGV key at q' with plaintext modulus 17.
Apply the same rounded switch and one q'P row per GLWE mask
polynomial. Coefficient zero is the declared signed result in
each destination ciphertext. The other coefficients carry private
LUT state. Packing a complete gain vector for the value consumer
needs further work and a separate output contract.

Use four independent key blocks. Warm up each block separately
with independently issued copies of the selected prompts before
the measured sign pair. The measured sign starts from encrypted
queries and keys. Charge source relin, both trace keys, low
switch, projected dimension switch, the stock BRK and three
destination rows. Record exact serialized key bytes, both phase
and sign request/reply shapes, setup, process CPU by stage, and
raw results. Check torus output error plus destination error
separately against the actual field-17 decode and the return
key's phase equation. At the untouched real attention cut retain
B168's 256 nonlinear gains and weighted projection as the
budget denominator. Estimate how far direct repetition of two
sign bootstraps misses it. Diagnostic CPU runs use the shared
allocator and no reserved throughput claim.

[Projected predecessor](166-projected-return.md) ·
[B173 witnesses](173-guarded-coordinates.md#small-next-discriminator) ·
[B168 paid comparison](168-shared-weighted.md) ·
[Binary block construction](https://eprint.iacr.org/2023/958) ·
[Known shared-mask extraction](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=41)

## Frozen theorem target · 2026-12-03 KST

On the canonical address interval `[0,2N)`, define the signed
lookup of an arbitrary half-table `T` by `T(k)` for `k < N`
and `−T(k−N)` otherwise. Prove the sign reversal on `[0,N)`
under the shift by `N`. Instantiate it in field 17 at degree
512. For an ideal F40 word `m`, use nearest-integer rounding
of `1024·768·m/2^46` followed by reduction modulo 1024. The
public threshold translation is an integral number of turns.
Prove that no such half-table returns the signed code −1 for
both head-2 words `153792282498` and `199638619910`. These
are exact ideal-word addresses for the fixed chart. The claims
concern a literal sign with one common table and leave different
phase encodings and encrypted address error separate.
[Exact witness source](../../experiments/stories_sign_alias.py)
