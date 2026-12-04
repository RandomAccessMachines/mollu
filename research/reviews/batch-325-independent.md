# B325 independent review · Headwise residual corrections

Reviewed the frozen protocol `91e80d1` and the exact replay at `7c4118a`. The independent checker directly forms the integer products for all 1,536 public rule/mask pairs, with no incremental mask recurrence. It rebuilds the fitted targets by Clenshaw evaluation and checks both reference bands using its own 160-bit rational square-root enclosure. It reproduced all six family counts, both selection ranks, and the disclosed error witnesses. [Frozen protocol](../batches/325-refined-heads-spec.md) · [Original receipt](../../benchmarks/batch-325-refined-heads.json) · [Independent checker](../../experiments/review_b325_refined_heads.py)

Let `p_h` be an original F22 per-head product and `p'_h` the new product aligned to F(22+k). Shifting the original residual and adding `Σ_h(p'_h−2^k p_h)` leaves exactly the F22 offset shifted by `k` and the sum of the new aligned products. This matches direct reconstruction on each of 2,048 checked coordinates for both selected entries. Gain-only correction keeps F12 differences and can use the signed integer gain increment. The shared F22 residual and energy separately pass the original chart transport and residual gates on the archive.

| Profile | Selection scope | Higher-precision operands | Held fitted robust upper bound |
| --- | --- | --- | ---: |
| F26 gain +4 | Selected from rows 0–7 | F14 gain on heads 0, 2, 3, 4, 6 | 0.000640775731 |
| Selective F24 | Retrospective across all 32 | F11 gain on all heads, F13 difference on heads 0 and 6 | 0.000492967814 |
| Full F24 control | Separate baseline | F11/F13 on all heads and a newly rounded F24 offset | 0.000329562687 |

The F26 nominee has eight held feature failures. Row 20, feature 31 attains the recorded outward bound, and a perturbation inside the actual inverse interval also exceeds the `0.0005` gate. No gain-only entry passes the held panel. The retrospective F24 mask reissues 4,096 difference words instead of 16,384 and retains about `7.03e-6` of the fitted error budget on the held panel. The replay leaves the calibration nominee unchanged and supplies no fresh-row qualification for the retrospective mask. The interval permits per-lane inverse errors of magnitude at most `3/25000`. It supplies no bound for an executed encrypted inverse or new native packing errors.

At N8192, two-component tight Q1 and Q0 coefficient frames cost 223,232 and 98,304 B with the archived B266 primes. Expanded requests plus the two B265 replies cost 1,884,160 B for the failed nominee and 2,107,392 B for the retrospective candidate. Granting free seed expansion yields 991,232 and 1,214,464 B. The matching freely routed CKKS forecast is 997,376 B, so the small compact advantage belongs only to the held-rejected nominee. Packed expansion, phase and security checks, and the encrypted successor remain outside these forecasts. B265's 1,706,258 B and 14.192 ms are separate native observations ending before the inverse. A timed follow-up requires a passing public selection on new rows and a realizable layout that accounts for the omitted costs. [Price and native scope](../batches/325-refined-heads.md) · [CKKS packet evidence](../../benchmarks/batch-324-dual-quantizer-price.json)

The independent checker passed on Darwin ARM64 with Python 3.12.12 under the project CPU allocator. It performed no encrypted or timing run.

```sh
python3.12 -B -S -m experiments.review_b325_refined_heads
```
