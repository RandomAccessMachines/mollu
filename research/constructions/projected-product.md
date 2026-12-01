# Direct projected degree-two key switching

## Abstract

FHE-010 combines the parity transition with quadratic correction. When a public computation needs only the even projection of an encrypted product in a smaller ring, one forward switch handles the linear and quadratic secret terms. The direct evaluator is the specialized kept output of a fused field switch. It removes an intermediate ciphertext and a source-key relinearization exposure from a two-stage design. The result neither restores level budget nor outperforms an already optimized fused projection.

## Construction and correctness

Write the source ring as the quadratic extension `R=S[X]/(X²−y)`. Over a negacyclic tower `S=Z_q[Y]/(Y^m+1)` use `y=Y`. Start with two affine ciphertexts under `s=s_e+Xs_o` and form the usual triple `(b,a,c)` with phase `b+a s+c s²`. Define its four source features and public coefficients as

$$
u=(s_e,s_o,s_e^2+y s_o^2,2s_e s_o),\qquad
v=(a_e,y a_o,c_e,y c_o).
$$

Publish affine rows under independent small-ring key `t`, one encryption of `g_j u_i+e_{ij}` for each feature and gadget digit. Each row uses a fresh independent uniform mask and independent error, as in FHE-007. Output `(b_e,0)+∑d_{ij} rk_{ij}`, where the `d_{ij}` expand `v_i`. Its phase is `E((b_1+a_1s)(b_2+a_2s))+∑d_{ij}e_{ij}`. The proof multiplies the ordinary affine inputs in the tower first and then applies the parity module phase identity. Lean proves the triple identity, four-channel formula and same-hop noise identity over a commutative ring. [Frozen targets](../batches/004-projected-product.md) · [Lean](../../Mollu/ProjectedProduct.lean)

Ciphertexts before the transition occupy three full-ring polynomials for the triple. Outputs occupy two small-ring polynomials. The complete construction takes the same coefficient modulus in the exact fixture. It carries the input product's scale in an approximate implementation. An auxiliary key-switch modulus drop does not implement application rescale. A useful approximate instance needs a small-ring parameter set at the required Q/P, explicit rounding/lowering contracts, application rescale and a retained-output budget.

## Falsifiers

`E(X)=0` while `E(X²)=y`. Dropping the odd limb of either input before multiplication is unsound on the frozen full phase domain. The combined quadratic feature is also necessary for some inputs. Over a field of characteristic other than two, on the five key probes `(0,0),(1,0),(−1,0),(0,1),(1,1)`, the evaluation matrix of the constant and the four features has determinant `−4`. This algebraic probe rules out three fixed public linear dictionary coefficients plus a constant on that key domain. Characteristic two, a domain constrained to `s_o=0`, and nonlinear selectors fall outside that dictionary argument. The accepted Lean theorems concern phase identities.

## CPU experiment and cost

The exact reference uses 24 paired symmetric-encryption trials with independent ternary source and destination secrets, independent uniform mask polynomials, bounded plaintext-multiple ternary noise, degrees 32 and 16, `q=65537`, `p=3` and seven balanced base-5 digits. Degree-two products are common and computed before timing. The paths all decrypt to the same projected product. The exact bound on added switch noise is `4md⌊B/2⌋p=2688` in coefficient units because each of the four channels uses `d` products of degree-`m` polynomials. The fixture's maximum centered product phase including switch noise stays below the wrap boundary. Observed largest added noise was 231 for the separate path and 216 for the fused paths. These magnitudes concern the finite experiment.

| Switch path | Size-16 products | Stored key coefficients | Median CPU time |
| --- | ---: | ---: | ---: |
| Source-key relinearization, then retained switch | 70 | 896 | 2.20 ms |
| Fused, compute both limbs and retain even | 84 | 896 | 2.77 ms |
| Fused, compute retained even limb only | 56 | 896 | 1.63 ms |

The fused paths use identical key rows coupled by joining or splitting their parity limbs. They give exactly equal retained ciphertexts. The comparator already using an optimized projected fused inner product has the same 56 products and storage. For a real backend, hoisting, basis operations, auxiliary modulus lowering, level-dependent limb sizes, NTTs and memory residency need to be charged. [Reference](../../experiments/projected_product.py) · [Raw observations](../../benchmarks/batch-004-projected-product.json)

## Security and relationship to prior art

Expose precisely the forward rows plus the two public keys in the FHE-007 conditional game. If the destination secret is independent of all source feature keys and unavailable to the adversary, a reduction can sample the source keys, shift a batch of same-target-secret RLWE rows by the known four payload families, and replace the complete target sample batch by uniform. The source challenge can then use its own IND-CPA game. This reasoning uses the matching error distribution and has no same-target key-dependent rows, key cycles, approximate decryptions or exposed target secret. A mixed program publishing a source relinearization or bootstrap row under that same source key loses the claim of avoiding such exposure throughout the transcript. No concrete target profile or full FHE security follows.

GHPS field switching and GHS projection supply the trace mechanism. Generalized BKS Algorithm 2 supplies a related multi-feature switch with one lowering. Park's coefficient and conversion methods, GL/TFB and other active fused-switching work are primary comparisons. Independent review found exact equivalence to the optimized projected two-feature full switch. The value is the precise cryptographic interface in forward-only layouts where a projection is already required. Keep it for modulus-compatibility tests. [Cross-construction sources](../literature/ciphertexts-and-ai.md) · [Independent review](../reviews/batch-002-006.md)
