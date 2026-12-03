# B254 specification for the rotation dependence bound

Frozen 2026-12-04 KST before the Lean proof. Let `G` be a
commutative additive monoid with decidable equality. For `k`
rotation identities use shifts `shift : Fin k → G` and count the
occurrences of each identity in a finite gate list. Define
`Mollu.FoldSupport.support` as the finite set of sums of the
shifts from all subsequences of the list. For an empty list the
set contains zero. Processing an identity takes the union of the
rest of the support and its translate by the identity's shift.

Register `Mollu.FoldSupport.support_card_le`. For every `shift`
and `gates : List (Fin k)` the conclusion is

```lean
(support shift gates).card ≤ ∏ j : Fin k, (gates.count j + 1)
```

The proof must cover arbitrary repeated identities and collisions
among offsets. The logical connection to a concrete feature DAG
uses the B252 rule that pointwise gates leave a path's source slot
unchanged and each path uses a subset of available rotation gates.
The theorem concerns that support enclosure. It does not certify
an encrypted gate, numerical error, runtime, or key bytes. The
native four-key branch tests those parts required by its own
accuracy and key-geometry contract separately.
