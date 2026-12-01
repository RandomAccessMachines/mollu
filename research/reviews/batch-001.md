# Independent review of batch 001

Reviewed 2026-12-01 with separate read-only agent contexts. The review baseline was the dated [frozen statement set](../batch-001-spec.md), followed by inspection and local replication on the implemented artifacts. The supplemental matrix projection and rounded-digit targets were reviewed separately.

| Role | Evidence | Conclusions |
| --- | --- | --- |
| Literature | Primary papers for CKKS, refresh, matrix-native contractions, precision management, and rotation schedules | NeuJeans, Fast and Fused, and Lodia predate generic public transform fusion and related sparsity choices. ARK and keyset work are close to an origin-change schedule. The narrower FHE-005 novelty is unresolved. |
| Cryptanalysis | Re-derived the shared-mask subtraction, found an exact two-row witness, and independently enumerated the square profiles | Exact recovery under $d>4E$, $q>2(dM+2E)$. Opposite-sign root fails for a concrete sample. The result concerns the repeated mask. Verified the BSGS regression and nonlinear or rounded-boundary caveats. |
| Mathematical and experimental review | Reproduced Lean build artifacts, exact reference, audit and kernel replay, five Python tests, both CKKS tests, and timing reduction from raw evidence | The formal properties match their domains. A common level drop is distinct from a rescale. The fixture proves no security target. Aligned timing ranges overlap for the full refresh. Distinct key storage and allocation are separate. |
| Supplemental proof review | Checked the matrix projection against Gentry–Lee Theorem 3.6 and Corollary 3.9, ran the rectangular Lean fixture, and checked 182,259 bounded signed integer cases for rounding | The projection starts with reciprocal-axis coefficient reindexing in place. Strict error spacing is necessary. The extensions preserve the main theorem scopes. |
| Supplemental security review | Independently compared the formal finite challenge with the intended modular distribution and checked all 1,401,138 mask–draw pairs | Counts of 9 zero-branch and 8 square-branch successes, each over 81 error pairs, give 1377/1458 for each public mask. The proof has the same scope as the earlier analytic derivation. |

## Specific dispositions

- **FHE-001.** Accept exact composition, support closure and capacity results and normalized CPU evidence. The abstract error lemma covers real slot perturbations. Complex CKKS accuracy remains empirical. Optimized width choice is within native single-layer BSGS and fixed DFT factors.
- **FHE-002.** Reject naïve noncentral convolution. Retain public action lemmas and the coefficient contraction theorem. Related-key exposure and full GL semantics remain open.
- **FHE-003.** Accept the public catalog planner. Independent review found the truncated-subtraction trap and the importance of the zero-gain condition. Valid mode certificates and end-to-end encrypted advantage remain open.
- **FHE-004.** Reject identical-mask compression. Lean proves the balanced challenge count, and finite enumeration establishes the uniform-difference comparison. Security for independent masks and full encryption remains open.
- **FHE-005.** Accept exact translated-group semantics and the fresh-key identity. The reviewer checked 6,224 comparisons against independent direct enumeration, including aliases and small moduli. Histogram scoring can lose to direct scoring on a dense cache. If rotations are prioritized, active offset 0 prevents a change and the maximum rotation saving is one. Backend refinement, practical benefit, and novelty remain open.

The independent research review is distinct from the kernel replay and exported-proof check. [Verification record](batch-001-verification.md), [Candidate registry](../candidates.json)
