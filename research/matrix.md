# Matrix secrets and trace contraction

## Abstract

Replacing scalar RLWE coefficients with general matrices exposes an algebraic obstruction. Ordinary convolution of affine ciphertext polynomials gives a multiplicative phase for every input exactly when the secret is central. Public left action remains valid for arbitrary matrix secrets. An independent constant-coefficient trace lemma records one accessible component of Gentry–Lee’s actual construction.

## Phase model and correctness

Over a unital semiring, take a pair $(a,b)$ with phase $a+bs$. If two such phases are multiplied, distributing produces terms such as $bs c$ with the secret between ciphertext coefficients. Ordinary convolution instead places all secret powers at the right. Applying the claimed equality to $(0,1)$ and $(r,0)$ yields $sr=rs$ for every $r$. This is also sufficient by distribution and reordering only the terms that involve $s$. Over $\mathbb Z/31$, $s=E_{11}$ and $r=E_{12}$ give $sr=E_{12}$ and $rs=0$. [Lean phase, iff proof, and counterexample](../Mollu/Phase.lean)

A public matrix $P$ can act on the left by multiplying both coefficients, giving phase $P(a+bs)$. Applying $P$ on the right to both coefficients gives phase $(a+bs)P$ under the conjugated secret $P^{-1}sP$ when $P$ is invertible. An algebraic transport identity also describes applying an automorphism to an affine ciphertext and its secret. A return to the original key generally requires supported switching. A related-key security argument would have to cover the joint distribution of all published keys for the conjugated secrets. [Lean phase actions](../Mollu/Phase.lean)

## Matrix-native baseline

Gentry–Lee uses a commutative multivariate ring with Gaussian-integer coefficients and a separate trace contraction. Its approximate embedding uses factors of the form $X^d-i$, $Y^d-i$, and $\Phi_p(W)$. In Theorem 3.6 and Corollary 3.9, reciprocal variables align an input's shared axis and the constant coefficient extracts the dot product. The coefficient computation reduces to ordinary matrix multiplication after basis indexing, and the full ciphertext product uses four component products and switching. Park’s earlier coefficient-domain method also reduces encrypted products to matrix arithmetic, with different layout and refresh requirements. Mali’s noncommutative matrix-ring approach uses an explicitly different secret-action and Module-LWE model. [Gentry–Lee](https://eprint.iacr.org/2025/1935), [Paper pp. 11–13](https://opencryptology.org/2025/1935/versions/20260428T172000Z.pdf#page=12), [Park](https://eprint.iacr.org/2025/448), [Mali](https://eprint.iacr.org/2025/972)

For shared indices $u,v\in\mathrm{Fin}(d)$, the signed exponent $u-v$ has residue zero modulo $d$ exactly when $u=v$. The Lean coefficient projection thus gives $AB^T$ for rectangular coefficient arrays after the second array is reindexed on its output axis. Its shared-axis column $v$ represents the reciprocal power $Z^{-v}$. The formal interface starts with those arrays. It covers the coefficient contraction, while reciprocal basis changes, slot semantics and the Gaussian cyclotomic quotient lie outside it. The executable case evaluates a $2\times3$ by $3\times1$ product and obtains $[0,9]$ modulo 31. [Lean trace component](../Mollu/Tensor.lean), [Reference](../experiments/Reference.lean)

## Complexity and security

The public left action uses two component matrix products and preserves affine size. Raw ordinary convolution has three coefficients. A central secret makes the phase compatible with that convolution but leaves degree growth, compactness and switching material to analyze. The support for future end-to-end security would need an explicit IND-CPA game with public key and switching material. No distribution or encryption algorithm is posited for the rejected noncentral construction.

In GL, a single trace contraction of $a\times d$ and $d\times b$ coefficient arrays can use any ordinary matrix product algorithm. Schoolbook work is $O(adb)$ and stores $O(ad+db+ab)$ coefficients. Cryptographic work includes four such contractions for affine pairs, level management and the stated switching phases. A coefficient-only multiplication benchmark would omit the cryptographic factors and give no valid advantage over optimized CKKS.

## Review and next work

The matrix-unit falsifier refutes the naive lifting. The phase actions and constant-coefficient theorem remain baseline components. A fair comparison for attention requires a concrete common shape, equal error and security profiles, and separate conversion and key-size metrics. Current matrix-native bootstrap research improves the conversion side and supplies the nearest additional baseline. [Independent review](reviews/batch-001.md), [Matrix-native bootstrapping](https://eprint.iacr.org/2026/956)
