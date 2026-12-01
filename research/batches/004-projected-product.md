# Batch 004 · Direct projected product switch

Frozen on 2026-12-02 after FHE-007 and FHE-009. FHE-010 combines field-switch parity with a typed quadratic correction. It tests whether multiplication followed by a required head-only transition can bypass a source-secret relinearization layer and retain the forward security model. Gentry–Halevi–Peikert–Smart field switching and Gentry–Halevi–Smart projection, GL/TFB and joint key switching are comparison targets. Novelty of the combined interface is unresolved.

Let `S` be a commutative ring, with quadratic-pair arithmetic for `X²=y`. Given pairs `b,a,c,s`, `quadraticPhase` is `b+a s+c s²` using that arithmetic. The degree-two triple for two affine inputs has coefficients `(b d,b e+a d,a e)`.

1. `Mollu.ProjectedProduct.product_phase`. The triple phase equals the product of the two affine phases for every pair of inputs, with no restriction on the secret.
2. `Mollu.ProjectedProduct.quadratic_head_phase`. The even phase is a module phase with constant `b_e`, mask `(a_e, y a_o, c_e, y c_o)` and secret feature vector `(s_e,s_o,s_e²+y s_o²,2 s_e s_o)`.
3. `Mollu.ProjectedProduct.single_hop_phase`. For every digit expansion of those four masks and every grid of affine rows under a target key with phases `g_j feature_i + e_ij`, the direct switch phase is the projected quadratic phase plus exactly `∑i,j d_ij e_ij`.

Compare a two-stage source relinearization and retained-limb switch, a full-output fused switch, and its direct kept-output computation, using matched output semantics and shared row distributions where applicable. Count encrypted products, gadget rows, modulus/scale changes and intermediate memory. Search for the mixed-term counterexample and rank loss from hoping the quadratic source features lie in the affine span. Both the same-input toy and any derived security lemma concern adversaries with no exposed destination secret, decryption oracle or destination-key-dependent ciphertexts. Depth restoration requires a further mechanism.
