# Batch 325 · Refine only the heads needed by the numerator

The frozen calibration chooses an F26 numerator that reuses
all the original F12 difference operands. It **fails on held
inputs**. A retrospective F24 profile reissues the F13
differences of two of the eight heads and passes all 32
ideal rows. This reduces the distinct high-precision difference
stream by 75% relative to the full F24 rollout. Hold it as a
layout diagnostic until it passes calibration and independent
new rows. [Frozen experiment](325-refined-heads-spec.md) ·
[Exact receipt](../../benchmarks/batch-325-refined-heads.json)

Every candidate derives the original release and energy once
with the same F22 residual. For its high numerator it scales
that residual and substitutes selected heads using the difference
between the new and old exact products. The existing offset is
scaled in place. This leaves the original prepared and model
transport gates unchanged. The inverse reference uses that same
F22 energy and an independent additive inverse allowance of
`3/25000`. B275's fitted normalized limit is `5e-4`.
[Frozen transport](265-paired-transport-spec.md) ·
[Normalized reference](275-rms-reference-join-spec.md)

| Rule | Calibration passes | Held passes | Passes on all 32 |
| --- | ---: | ---: | ---: |
| Selected gains, +1 to +3 bits combined | 0 | 0 | 0 |
| Selected gains, +4 bits | 3 | 0 | 0 |
| Selected gains and differences, +1 bit each | 128 | 36 | 34 |
| All gains +1 bit, selected differences +1 bit | 226 | 86 | 82 |

Among 1,536 rule/mask entries, the calibration policy chooses
`[0,2,3,4,6]` at gain F14. Its fitted robust maximum upper
endpoint rises from **0.000496065758** on calibration to
**0.000640775731** on held rows. Row 20, feature 31 supplies
the held upper witness. No gain-only rule in the roster passes
the held panel. The best all-row candidate refines every gain
and only the differences of heads `[0,6]`. Its held fitted
robust maximum upper endpoint is **0.000492967814**.
The independent-offset full F24 control gives **0.000329562687**.
Selection on the full archive is a diagnostic and exposes
little unspent headroom.

| N8192 B266 geometry | Expanded panel forecast | Free compact seed forecast |
| --- | ---: | ---: |
| F26 calibration nominee | 1,884,160 B | 991,232 B |
| F24 two-right-head diagnostic | 2,107,392 B | 1,214,464 B |

These byte counts retain the F22 residual and its original
energy at B265's transport boundary. They exclude actual slot
routing, any higher-precision numerator reply, and the inverse
consumer. The coalesced seed projection charges the same
two-limb modulus to the whole compact frame. The ordinary
B266 expanded profiles were already more expensive than the
incumbent at these endpoints. The cheaper compact figures are
grants, and CKKS can also exploit compact owner inputs. A valid
follow-up needs actual paid masks and broadcasts, a new phase
check for the energy, and an optimized CKKS layout.
[B265 measured control](265-paired-transport.md) ·
[B266 basis and phase refusal](266-bgv-row-pair.md)

```sh
python3.12 -B -S -m experiments.stories_b325_refined_heads --verify
```
