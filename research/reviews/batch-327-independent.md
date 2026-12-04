# B327 independent review · Shared F13 release contraction

Reviewed the frozen scope at `dcda3da` and the replay at `3dc54b3`. The independent audit directly recalculates all 8,192 gain assignments from the exact owner factors, with the F22 offset fixed. It compares maximum residual errors to exact prepared and model references and verifies the archived feature covers against every candidate in the two infeasible rows. It also reproduces the selected prepared-only gains, the retrospective joint minima and the complete F40 cross energy. [Frozen scope](../batches/327-shared-f13-difference-spec.md) · [Main receipt](../../benchmarks/batch-327-shared-f13-difference.json) · [Independent checker](../../experiments/review_b327_shared_f13.py)

| Row and tokens | Minimum prepared residual error | Minimum joint maximum error |
| --- | ---: | ---: |
| 6, `[163,271]` | 0.0004180334507424 | 0.0005175096974710 |
| 11, `[16,304]` | 0.0005036619950545 | 0.0005705864828798 |

Row 11 cannot meet even the prepared `0.0005` tolerance anywhere in the frozen floor/ceiling bracket. Row 6 can meet the prepared gate and still has no jointly eligible assignment. No alternate gains outside the eight independent brackets were tested. Releasing the F24 numerator directly passes both physical residual gates on all 32 rows. Exactly 599 of 2,048 F24 words are divisible by four. Keeping this F24 ciphertext alters the allowed interface, and an exact F22 retag is unavailable for most words. The model-checked F40 continuation stays unchanged in this experiment.

Physical value comparisons recover 24 distinct gain panels, eight shared difference panels and one offset panel in the rejected F22 route. The F24 diagnostic uses 16, eight and one. At either size the two profiles occupy the same five or three optimistic input frames, respectively. These give 665,600 / 917,504 tight recurrent bytes at N4096/N8192 on the variance-only floor. Substituting the literal B326 passing Q widths gives 715,776 / 978,944 B for the F24 diagnostic, just 4,096 / 18,432 B below CKKS with compact input granted to both. The substitution is a byte calculation. It neither realizes the layout nor applies the B326 phase result to its encrypted execution. Paying expansion, broadcasts and the next encrypted consumer could consume the remaining allowance. Word-byte and tight-byte figures are modeled separately from B263/B265 observations. [Price comparison](../batches/327-shared-f13-difference.md) · [Clean phase requirements](batch-326-independent.md)

The independent replay passed on Darwin ARM64 with Python 3.12.12 under the project CPU allocator. No encrypted run, timing, novelty result, or matched security claim was established by this review.

```sh
python3.12 -B -S -m experiments.review_b327_shared_f13
```
