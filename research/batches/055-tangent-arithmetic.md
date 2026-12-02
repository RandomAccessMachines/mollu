# Batch 055 exact tangent arithmetic and sampling obstruction

Freeze on 2026-12-03 KST before proving the claims.
[Field projection test](055-field-jet-ffn.md)

## Frozen targets

For a commutative ring \(R\), a polynomial \(F\in R[X]\)
and \(x,h\in R\) with \(h^2=0\), prove
\[
F(x+h) = F(x) + h F'(x),
\qquad
F(x+h)-F(x-h) = 2h F'(x).
\]

In \(\mathbb Z/p^2\mathbb Z\) take \(h=pU\). The second
identity makes a signed two-direction tangent exact
modulo \(p^2\). For an odd prime \(p\), the difference
is in the ideal \((p)\), and division by \(2p\) recovers
\(UF'(G)\bmod p\) after release. Changing the plaintext
basis for continued encrypted evaluation requires its own
backend phase and representation proof. A per-lane
plaintext modulus \(p^2\) spends approximately twice the
bit capacity delivered by the tangent. No word-size or
noise gain is assumed.

For a commutative coefficient ring \(A\) of the ciphertext
phase, prove an additional conditional handoff. If \(p\)
is a unit in \(A\) and the normalized phase satisfies
\(p^2\phi = p\,m + p^2e\) then \(p\phi=m+p e\).
The same phase has the lower plaintext normalization
after the plaintext message is known to be a multiple
of \(p\). The hypothesis says nothing about how the
composite encoder, representation changes, scale residues
and error satisfy this equation in a concrete library.

For a field \(K\) and any finite set \(S\) of nonzero sampled
directions, prove existence of a polynomial \(F\) of natural
degree at most \(|S|+1\) that vanishes at every direction
in \(S\) and has \(F'(0)\ne0\). The witness is
\[
F(X)=X\prod_{s\in S}(X-s).
\]
It agrees with the zero polynomial on all these
evaluations. Consequently fewer than \(d\) nonzero
directions cannot recover every first coefficient of a
polynomial of degree at most \(d\). This is a lower bound
for arbitrary polynomials in the sampled direction.
Special structure and other evaluation models have
separate costs.

Square-zero forward differentiation and coefficient recovery
by summing samples on a circle have established precedents.
The contribution considered here is the mapping to exact
encrypted gated contractions and a measured or bounded
cost comparison on their workload.
[Wengert](https://www.cs.princeton.edu/courses/archive/fall19/cos597C/files/wengert1964.pdf) ·
[Bornemann](https://arxiv.org/abs/0910.1841) ·
[HElib prime-power slot arithmetic](https://eprint.iacr.org/2020/1481)
