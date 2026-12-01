# Batch 002 fundamental targets

Frozen on 2026-12-02 before proof development. Baseline is `ccdbb42`. These are exact interfaces over the declared alphabets and rings.

## FHE-006 · Compact exact decoding with two-sided and polynomial secret actions

1. `Mollu.FeatureClosure.eval_surjective`. Let `C` be an F-vector space, `K` a finite key set, and `ev : C →ₗ[F] (K → F)` the family of exact linear decoders over a field. If the range contains the constant one, is closed under pointwise multiplication, and separates the keys, every function on `K` has a preimage. In particular this holds if there is any public exact product gate with output in the same ciphertext space and validity for all input pairs.
2. `Mollu.FeatureClosure.card_le_dimension`. Under those hypotheses and finite dimension of `C`, its dimension is at least the number of distinct keys distinguished by `ev`.
3. `Mollu.FeatureClosure.sandwich_seam_eq`. For rectangular ciphertext arrays and independent left and right secret actions, optimistically multiply as `C * J * D` using a common public seam `J`. If the left secret action has a unit anchor and the right secret action has a unit anchor, and the phase semantics multiply for every pair of ciphertext arrays, then the public seam equals the right secret column times the left secret row. The anchors are coefficients fixed to one, and no secret-dependent choice of probe arrays is needed.

Scope includes the whole ciphertext vector space, exact phase multiplication and no noise rounding. In the sandwich model correctness fixes the entire seam, including open key coordinates at the anchors. Test both virtual constructions for finite nonvacuity and do not turn the obstruction into a claim about GSW, Mali's superoperators, or other rounded, noisy, typed or depth-dependent representations.

## FHE-007 · Even-limb transition from a quadratic ring to a rank-two module

Let `R = S[X]/(X²−y)`, represented by even and odd coefficients over the commutative ring `S`. In power-of-two negacyclic applications `S = Z_q[Y]/(Y^m+1)` and `y = Y` is a unit.

1. `Mollu.Parity.even_phase`. Given arbitrary ring pairs `b,a,s`, applying the even projector to the phase `b+a*s` gives exactly the phase of a two-component module ciphertext with constant `b_even`, mask `(a_even, y*a_odd)` and secret `(s_even,s_odd)`.
2. `Mollu.Parity.head_action_iff`. When `y` is invertible, left multiplication by a public ring pair descends to multiplication of the even limb alone exactly when its odd limb vanishes. More precisely the intended head action is multiplication by the even limb of the multiplier, and the claim quantifies over all input pairs.
3. `Mollu.Parity.switch_phase`. For an arbitrary finite module rank and gadget length, exact digit expansion and stipulated affine row phases under a destination key give the projected phase plus exactly the sum of the digit-weighted errors after switching.

Test explicit ring realizations over a finite modulus and preserve the failure witness for arbitrary mixed multiplication. Attempt a projection-first refresh design that consumes one limb and stays in the destination representation across a restricted public workload. All conversion and subsequent bootstrap costs and the forward-only scope must be visible. A deterministic conversion establishes algebraic correctness and cannot by itself prove joint independence of the two projected mask rows.

## FHE-008 · Indexed public evaluation-key reconstruction

1. `Mollu.IndexedSeeds.support_bound`. For any finite seed set and deterministic expansion, the number of possible mask vectors conditional on the fixed public context is at most the number of seeds. Independent uniform mask words can have strictly larger support. A public seed enables direct consistency checking.
2. Compare a sequential SHAKE256 mask stream and indexed SHAKE256 row reconstruction at equal serialized seed bytes. Prove equality of mathematical payloads after generating evaluation rows with each representation, not equality of the two mask streams. Uniformity and reductions are conditional on a specified programmable random oracle and a forward-only key graph. Baseline key compression and public-seed assumptions are distinct from the timing claim.

## FHE-001 companion · The criterion for collapsing periodic layouts

Freeze the following extension before proof. For additive `π : H →+ G`, the grouped coefficient `foldOffsets π A u j` sums all offsets `k` with `π k = u`. If two widened rows have the same quotient index, applying a widened table to every periodic input gives equal outputs at those rows exactly when all their grouped coefficients agree. This tests a factor independently of the representation used to store its masks. Taking a section gives a quotient table, with the frozen periodic lift and complex residual targets in the refresh workstream specification.
