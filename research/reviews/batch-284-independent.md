# Batch 284 · Independent prime scout review

The frozen four-row scout at `a553da1` reproduced the exact
receipt. An independent closed-form replay of the cosine and
inverse baby scales matched every row's maximum guard ratio,
both strict integer thresholds, and the earliest compatible
primes at or above those thresholds. The receipt SHA-256 is
`949d2f556be1d4b586478b54c9d76afc438f3bd19d36108b4cc42f9ac3519248`.
[Frozen roster](../batches/284-prime-scout-spec.md)
· [Exact scout](../../benchmarks/batch-284-prime-scout.json)

All four rows satisfy the declared strict guards and the
modulus-size screen. The swap of q4 and q12 has the least exact
QP product in this roster, at about `429.566113` bits. Its
q5 and q13 thresholds are 6,206,681 and 67,038,684 before
rounding to the first admissible primes. The selected primes
are 6,258,689 and 67,043,329. The two positions affect
separate stages, because the inverse consumes the output of
the stock sine at its restored input scale. Their guard
ratios decrease with the chosen prime. The selected row's
largest eighth-power ratios are `0.994472` and `0.586225`.
These are scale inequalities with a strict margin, not
estimates of numerical precision.

At the fixed q0 used here, the unsaturated CtS gain times
its one-factor encoding scale is proportional to `F·q14`.
The first splitting prime that preserves the B281 product
at F = `2^24` is 35,184,372,121,601. Exact search confirmed
the distinct primes and QP product. This is a public scaling
proxy. The native encoded coefficients require a separate
comparison. [B281 geometry](../batches/281-wide-energy.md)

## F25 under the gain constraint

Let `f=log2(F)`. Keeping the B283 q0, q1 and P0 and requiring
`F·q14 ≥ 2^20·q14_B281` lets the directed scalar width upper
bound grow by at most `f−20` bits. At output scale at most
`2^33`, the B283 directed lower bound is
`3748711/15360 + (209/48)(f−24)`. Its slope exceeds the
budget slope by `161/48`. Combining these bounds with the
strict ordinary size screen requires
`f < 1251029/51520 ≈ 24.282395`. At `f=25` the directed
lower width exceeds the budget by at least
`36971/15360 ≈ 2.406966` bits. This exclusion already grants
a top prime as small as the product bound permits.

The constraint ruling out F25 concerns the same strict
scale schedule, fixed basis endpoints other than q14, the
gain floor, and output cap. Alternative gain placement,
output and basis contracts, and other evaluation schedules
remain open. The replay used exact arithmetic without new
keys or ciphertexts.
[B283 derivation](batch-283-independent.md)

```sh
python3.12 -B experiments/stories_b284_prime_scout.py --verify
```
