# Batch 029 an unscaled row selector at the smallest batching prime

Freeze the 512-projection and Q/P contract from Batch 026.
Use `T=65537`, the smallest full batching prime for this
ring that accommodates the signed raw dot bound. The field
contains the short square root `256²=−1`. Both arms use
public weights, fresh ciphertexts and centered
Q lifts for the public reduction selector. The control uses
the normalized selector and the fixed BFV scale from Batch
028. The candidate carries the factor of two from the
unnormalized selector in its modular scale.

Let S be −Q mod T and let a stage have input scale rS.
Write U for the sum and V for the invariant product of the
input and its rotated copy. V has scale r²S. Multiply U's
coefficients by r and change its scale to r²S. If R is zero
on the value row and two on the parity row, compute
`2U+R(V−U)` and change metadata scale to `2r²S`. Thus the
next r is `2r²`. No plaintext division occurs. For the
three rounds the alignment scalars are 1, 2 and 8.

The actual polynomial lift for R must have centered
coefficient ℓ1 norm 257. Check actual slot semantics through
the encoder and every intermediate encrypted stage. Run
three fresh key and encryption draws per arm at full Q.
Preserve exact success or the first observed discrepancy.
No timings are taken. A later experiment may reduce key
prefixes only if the resulting circuit is exact.
