# B327 · One F13 difference stream misses the F22 release gate

Sharing all eight F13 difference panels across the three residuals leaves two rows where no assignment of floor or ceiling F9 gain words meets the original F22 release contract. The exact F24/F17 cross statistic still passes every fixed clear continuation gate. Retain the original F10/F12 release and the stronger CKKS comparison. The cheaper shared stream is outside the accuracy contract and earns no encrypted run. [Frozen specification](327-shared-f13-difference-spec.md) · [Executable comparison](../../experiments/stories_b327_shared_difference.py) · [Raw indexed receipt](../../benchmarks/batch-327-shared-f13-difference.json)

## Exact finite decision

The shared F22 residual is `O22 + Σ G9 D13`, using the unchanged F22 offset. For each row the eight gains each have two possible words in the F9 floor/ceiling bracket. The replay checks all 8,192 schedules across 32 rows. Its retrospective feasibility check uses the intersection of two exact integer intervals for each feature. If the physical prepared and model references are `p` and `m`, eligible F22 words lie in `[ceil(2^22(max(p,m)−1/2000)), floor(2^22(min(p,m)+1/2000))]`. The interpreter checks membership independently against both full integer-domain absolute maxima. No output or criterion is rounded before comparison. [B266 exact operands and references](../../experiments/stories_b266_bgv_row_pair.py)

| F22 release selection | Peak prepared error | Peak model error | Rows failing at least one gate |
| --- | ---: | ---: | --- |
| Frozen F10/F12 control | 0.000405901352 | 0.000476399554 | 0 |
| Shared F9/F13 with nearest-even | 0.000779529458 | 0.000744230891 | 7 |
| Shared F9/F13, client minimizes prepared error | 0.000503661995 | 0.000610291088 | 3 |
| Shared F9/F13, retrospective joint minimax | 0.000570586483 | 0.000555925279 | 2 |

Row 11, tokens `[16,304]`, fails even when the client sees the exact prepared reference. The best prepared error is `0.0005036619950544718`, attained at feature 5 on the chosen gain words. Row 6, tokens `[163,271]`, does have an assignment that meets the prepared gate. Its joint minimax is `0.0005175096974709831` at model feature 19, above `0.0005`. Row 6 belongs to the first-eight calibration subset and row 11 to the last-24 audit subset. The receipt records eight interval masks covering all 256 assignments for row 6 and seven masks covering all 256 for row 11. Each mask has a feature index and exact admitted word bounds. The obstruction concerns this fixed offset and these binary brackets on the audited rows.

Selecting by prepared error requires row-dependent access to the original gain, difference and offset operands, including enough precision to form the prepared reference. The straightforward client search evaluates up to 256 sets of 64 eight-term residuals, and emits only eight gain words for this stream. The evaluator receives no model reference or selected completed residual. The retrospective joint minimax uses both references only to rule out stronger selections. The screen does not measure preparation time or establish that the same operands are available before an encrypted Transformer stage.

## The independent cross statistic and the wire grant

The same F24 numerator and F17 coarse residual produce `H = Σ V(U−64V)` in F40. The replay checks the exact square-difference identity per row and independently reproduces the earlier outward `1e-12` bounds. Maximum transported-chart, normalized fitted and normalized model errors are bounded above by `0.000499594316`, `0.000389316081` and `0.000676800024`, respectively, including the declared inverse perturbation for normalization. The observed inclusive H interval has `8,899,605,399,533` codes and dominates the signed word capacity. No division by a fixture gcd is used. [B324 independent cross controls](../../benchmarks/batch-324-cross-energy-exploratory.json) · [B326 clean phase](326-cross-energy-phase.md)

Three gain families, one difference family and one physically identical offset array contribute 19,200 raw scalar slots. This counts 24 gain panels of 32 values, eight difference panels of 2,048 values and one offset of 2,048 values. The favorable charge grants free unpacking, gain broadcast and exact retagging, then includes separate Q1 residual and Q0 chart frames. Ordinary full panels need 17 or 9 request frames. The raw-slot grant needs only 5 or 3. The shared case ties the comparable CKKS native coefficient counts at 851,968 and 1,179,648 bytes. The tighter forecast below uses prime widths. [B324 byte model](324-dual-quantizer-price.md)

| Recurrent tight coefficient forecast | N4096 | N8192 |
| --- | ---: | ---: |
| Shared F13 with full input panels and [44,57]-bit Q | 1,906,688 | 2,158,592 |
| Shared F13 with free raw input packing and [44,57]-bit Q | 665,600 | 917,504 |
| Same raw packing, substituting B326's first clean compatible Q widths | 715,776 | 978,944 |
| CKKS with the same free raw packing | 719,872 | 997,376 |

The priced [44,57]-bit witnesses match the already failed B326 clean phase basis. Substituting [51,57] and [50,57] only combines B326's separately checked widths with the B327 frame grant. The remaining forecasts of 4,096 and 18,432 fewer bytes exclude real unpacking, an encrypted inverse and the subsequent consumer. None of the forecasts bypasses the original F22 release failure. They are neither serialized measurements nor estimates of matched security. [B326 width sweep](../../benchmarks/batch-326-cross-energy-phase.json) · [B327 prime witnesses and byte model](../../benchmarks/batch-327-shared-f13-difference.json)

Using the F24 numerator itself as a separate release meets the two physical residual bounds on all 32 rows. Its respective maximum errors are `0.000153794500` and `0.000334192366` rounded up to `1e-12`. Only 599 of 2,048 words are exactly divisible by four. Thus this diagnostic gives a different unit and would need a consumer that accepts F24, or a charged down-quantization with the appropriate semantics. Its compact forecast stays at five or three request frames despite eliminating the separate F9 gain family. It inherits the independent cross phase obstacle. [Diagnostic rows and geometry](../../benchmarks/batch-327-shared-f13-difference.json)

## Reproduction

Run `python3 -m experiments.stories_b327_shared_difference --verify` from the repository root with the supported Python environment. The exact replay passed on macOS ARM64 and Python 3.12.10 under CPU lease `350f2dfc-d32b-41a1-9a1e-96ba1308aebb`. The source uses the pinned B219/B170 fixtures, the B324 independent cross result and the frozen specification. No encrypted execution, timing, new security result or Lean theorem is part of this batch.
