# Decisions on the smaller transform prime and native cosine

| Question | Evidence | Decision |
| --- | --- | --- |
| Can changing the CtS prime admit F24 at the retained public encoding scale? | All four exact B284 rows pass all strict guards using the new CtS-only prime. The least-product row fits below 430 bits. | Retain exact scale and public gain feasibility. The moving-endpoint certificate excludes F25 under the same schedule and budgets. [Exact search](../batches/284-prime-scout.md) · [Independent review](../reviews/batch-284-independent.md) |
| Does the selected larger input scale qualify the native scalar? | The real public diagonals differ by at most one stored Q0 integer, and the observed T16 local error falls below 7e-9. The cosine introduces 0.0102134 error and the inverse fails at 88.2740. | Reject the selected native scalar before a high refresh-bank run. Test which part of the cosine causes that error. [Native trace](../batches/285-scalar-trace.md) · [Independent review](../reviews/batch-285-independent.md) |
| Does coefficient rounding alone explain the cosine? | B286's directed coefficient-only comparison misses the frozen attribution gate. The subring replay agrees with the archived transparent stages. The four drops sum exactly on the fixed integer powers and the upper Q10 drop dominates. | Close the single-cause explanation and the simple drop reorder. Screen rescale and multiplier precision together in any revised profile. [Exact attribution](../batches/286-cosine-rounding.md) · [Independent review](../reviews/batch-286-independent.md) |
| Can stock prime reallocation make the critical stage reach scale 2¹³? | The upper giant log-scale bound is at most 101059/8192 at F24 and drops with F under the same guards and budget. | Close that headroom target in the stock family. Test alternative factorization and retain the archived numerical gate. [Conditional theorem and prime floors](../batches/287-upper-giant.md) · [Independent review](../reviews/batch-287-independent.md) |

B281's prepared wide-energy producer remains qualified on its
sampled inputs. There is no new complete encrypted comparison,
runtime improvement, uniform precision certificate or security
equivalence claim. [Continuation](../continuation.md)
