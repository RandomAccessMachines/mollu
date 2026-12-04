# B324 · Decouple the Stories260K numerator and squared-energy precision

The ideal joined output tolerates a lower-width energy than the normalization numerator. Thirteen of the 784 fixed tuples pass the model and prepared transport gates and the fitted and model continuation gates under the added inverse perturbation allowance on all 32 rows. Every survivor uses the F11/F13 numerator. The F22 release and F22 energy can share their complete owner operand stream. The tested F20 calibration nominee preserves the fitted continuation on held rows and fails the separate transported-energy gate. [Frozen scope](324-dual-precision-spec.md) · [Exact replay](../../experiments/stories_b324_dual_precision.py) · [Raw precision receipt](../../benchmarks/batch-324-dual-precision.json)

## Finite precision and range

Each path retains the eight owner factor products per feature and its rounded encrypted offset. The release keeps the B266 F10/F12 words exactly. The replay recomputes their exact prepared and model gates from the original reference, with all32 maxima below `4.060e-4` and `4.764e-4`, respectively. For the higher-precision numerator the normalized target is the B275 fitted F46 residual weighted by the archived polynomial gain and public gamma. The ideal gain is now computed from a separately quantized energy as `8/√(9+7e)`. The exact real layout uses the full fitted and model gates, and the perturbed column encloses every lane inverse error of magnitude at most `3/25000`.

| Numerator | Calibration charged nominal / perturbed | Held and whole charged nominal / perturbed | Whole normalized-only nominal / perturbed |
| --- | ---: | ---: | ---: |
| F10/F12 | 0 / 0 | 0 / 0 | 0 / 0 |
| F11/F12 | 0 / 0 | 0 / 0 | 0 / 0 |
| F10/F13 | 19 / 17 | 0 / 0 | 0 / 0 |
| F11/F13 | 19 / 19 | 13 / 13 | 19 / 17 |

The F10/F13 and F11/F13 calibration-only charged nominees both select energy F10/F10. With the F11/F13 numerator the sole held failure is row 9, query `[382,86]`. Its transported energy chart is within `4.946e-4` of the prepared chart across the held panel, and differs by over `5.2879e-4` from the model chart at row 9. The held fitted nominal upper endpoint is `3.373362e-4` and the perturbed endpoint is `4.0722558e-4`. The relaxed F11/F13 calibration nominee chooses energy F7/F10 and misses the fitted gate on six held rows. The nominees and their failures preserve the original calibration split and decision order. [Panel counts and witness rows](../../benchmarks/batch-324-dual-precision.json)

| Energy owner pair with the F11/F13 numerator | Squared-energy integer unit | Codes from all32 observed extrema | Codes around frozen calibration center | All32 fitted upper bound under inverse perturbation | Scope |
| --- | ---: | ---: | ---: | ---: | --- |
| F11/F13 | F48 | 2,278,059,944,631,544 | 3,026,767,319,210,743 | `0.000273863562` | Shared high-precision control |
| F10/F12 | F44 | 142,368,408,103,648 | 189,202,554,059,747 | `0.000329562687` | Shares the entire released residual producer |
| F11/F10 | F42 | 35,585,367,749,185 | 47,293,879,268,949 | `0.000403127650` | Smallest retrospective charged energy width |
| F9/F10 | F38 | 2,223,928,538,802 | 2,955,521,439,389 | `0.000499914155` | Smallest retrospective relaxed width |

The F21 energy uses about 64 times fewer observed contiguous integer codes than the shared F24 energy. It shares the numerator's F11 gain and needs a third difference precision and third offset precision. The F22 energy shares the complete low residual with the release and leaves two gain, two difference and two offset precision families across the complete circuit. The minimum relaxed F19 energy has all nine families. Its transported chart misses at calibration query `[423,111]` and held query `[455,195]`, even though the held fitted error narrowly survives the perturbation. These tuples come from the frozen roster and are labeled retrospective when calibration did not select them. The difference gcd for each row in the table is one on all32. Code ranges and the raw operand/residual/square extrema are exact, with field reduction and prime instantiation separate.

## Decision interface

The old F24 shared case exactly agrees with B323's held fitted and model enclosures. Intersecting each feature's allowed scalar bands supplies the 784-tuple census. The detailed rows independently check a directed 160-bit inverse interval through each feature and reproduce the endpoint gate decisions. The independent B324 reviewer inverted the bands into exact squared-energy intervals and recovered the same finite charged minimum and passing counts. [B323 independent baseline](../reviews/batch-323-independent.md)

The numerical split passes on some fixed tuples and has two pricing branches worth distinguishing. The smallest field shrinks the integer energy carrier and introduces another distinct factor stream. The F22 reuse case lets the evaluator square the state it would return at the original transport boundary and requires a distinct high-precision numerator. Alias counts only identify semantic matches. Deriving either candidate from encrypted owner inputs requires priced packing, field choices, key material and a continuation join. Here B265 supplies only the measured prepared transport cutoff. This replay has no native phase, matched-security, or throughput result.

The precision replay was run with Python 3.12.12 on Darwin ARM64 under the cooperative CPU allocator. Reproduce the dated freeze and complete outcome with:

```sh
python3.12 -B -S -m experiments.stories_b324_dual_precision --verify
```
