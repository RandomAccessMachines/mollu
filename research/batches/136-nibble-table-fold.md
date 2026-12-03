# Batch 136 · Word-wise factored lookup and projected fold

Protocol frozen 2026-12-03 KST before native implementation.
The exact ordinary polynomial requires hundreds of bits at
the centered output. This alternative uses the existing
piecewise cubic and exact BGV arithmetic. The input issuer has
the same clear gap and projected unary operands as the B132
issuer. It issues two factorized selector ciphertexts, four
rounded right-operand ciphertexts, and a mean ciphertext. It
never issues a selected coefficient or a folded answer.
Generating the factors from encrypted intermediate activations
is a separate obligation. The current cut is terminal.

Use the exact B102 table and B129 shift-27 right operands.
Split the public-format private index `I=(gap_word >> 38)+128`
into high and low nibbles. The two selectors are one-hot for
the respective nibble. Write each value in the two native
BGV rows at column `query + 32*headWithinRow + 128*grade`.
The grade `4i+k` serves simultaneously as a nibble index and
one of the four cubic coefficient indices. Let `Rot_s(x)[j]`
read the input at `j+s` modulo the native row length. Apply
the public diagonal map for the low selector with rotation
`4·128·s` and multiplier `Table[i,(i+s)%16,k]` at `4i+k`.
Use four baby and four giant positions for the map. Multiply
by the high selector, relinearize and rescale. Four doubling
rotations along the nibble index sum its 16 values. The
output at grade `g` is now the coefficient numbered `g%4`.
Rotate it by `128s` for each `s` in `0..3` and multiply by
the issued weight for coefficient `(g+s)%4` and feature `g`.
Sum the degree-two products, relinearize once, rescale and
add the signed mean. Use two head gathers, a position-zero
mask in each feature group, the row swap and two reverse
broadcast rotations. Every repeated output must be correct.

Use `N=16384`, plaintext prime `3064823809`, ordered Q
`18014398510661633, 9007199255560193, 9007199255658497` and P
`36028797019389953`. Choose selector and right operand scales
so rescaling yields scale one at the two product boundaries.
Centered plaintext decoding uses denominator `2^30`. Require
exact agreement with an independent signed reference in all
16,384 slots and `1/2000` maximum error against the B132
archived model features. Verify every stage untimed on the
separate warmup, including degree-two products when practical.
Preserve any exact failure and identify its first stage. One
narrower follow-up is allowed only if the first failure
supplies a specific parameter or implementation explanation.

Model 5 encrypted products, 2 relins, 2 rescales, 18 Galois
actions and 14 unique Galois materials pending runtime
inspection. Price all emitted keys, relinearization and
prepared diagonals. At `N=16384` and word-sized residues,
the modeled payload counts omit serialization metadata.
Security and performance need separate evidence.

Compare against B135's accurate native-real CKKS. Run the
same complete 32-query roster and warmup, charge the entire
issuer and signed decoder separately, and count online
lookup, selection, value fusion and head fold. If the BGV
profile is exact in its pilot, use four paired fresh key
blocks with alternate order, one timed packet per arm and
block, `GOMAXPROCS=2`, `GOGC=100` and `GOMEMLIMIT=2000MiB`.
Report diagnostic paired CPU, per-request input and output
wire, reusable key bytes and preparation. Promotion needs
five percent lower online CPU in the paired median and a
gain in every block, plus lower input + output + key bytes.
Use the same release and tolerance. Keep any result scoped
to the prepared terminal cut, with separate security and
cryptographic ingress claims.

## Frozen Lean target

Given two one-hot selectors `select_i(a)`, `select_j(b)`
over finite values and a public table indexed by their
pair, the sum of `select_i(a)·select_j(b)·T[a,b,k]` equals
`T[i,j,k]` for each coefficient index `k`. Contraction by
arbitrary feature weights commutes with this selection.
The theorem is over a commutative semiring. No assertion
of decryption or admitted error belongs to this theorem.

[B129 rounded weights](129-rounded-value-weights.md) · [Prior BFV selection](https://globals.ieice.org/en_transactions/fundamentals/10.1587/transfun.2023EAP1114/_f) · [Private embedding lookup](https://arxiv.org/abs/2606.03191v3)

## Frozen diagnostic follow-up

The first pilot decoded every coefficient-selection slot
and failed every slot of the degree-two weighted accumulator
at Q1, before key relinearization and the next rescale. The
wrapped phase residual and the subsequent Q0 error justify
one width test. Replace only the two primes consumed by
rescaling. Use Q1 `576460752304439297` and Q2
`576460752304832513`, the first two primes congruent to 1
modulo 32768 above `2^59`. Keep the original Q0, P, 32-bit
plaintext modulus, key levels, ring, and order. This raises
the ordinary QP exposure at the same key byte count.
Test whether widening restores the raw weighted contraction
and locate the first remaining carry or wrap if accuracy
still fails. Run one untimed key draw with both packets and
all trusted checks, then stop this width branch.
