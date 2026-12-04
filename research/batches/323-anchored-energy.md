# B323 · Close the frozen feature-anchor split at F44

The frozen anchor enlarges both held-out channels compared with the original energy word. Even if the linear channel is divided exactly by its public factor of two and both channels share one physical BGV frame, the quadratic channel needs a larger field than direct energy. The one-frame price fails to improve B266's rejected endpoint. Keep B265 as the measured prepared CKKS control. [Freeze](323-anchored-energy-spec.md) · [Exact receipt](../../benchmarks/batch-323-anchored-energy.json)

## Fixed words and width witnesses

Build the B266 F22 residual from the original encrypted-factor contract's quantizer, then freeze the public anchor at the rounded featurewise mean of the first eight archived rows. The remaining 24 rows are held out. The anchor's energy is `39,945,398,323,438`. The exact all-32 replay preserves the original residual and energy words and both complex `5e-4` gates in the clear model. For each F22 residual `x`, compute `d=x−a`, `L=2Σa·d`, and `H=Σd²`, with `E=Σa²+L+H`. Each sum of products is at F44. [B266 original quantizer](266-bgv-row-pair.md) · [B265 prepared contract](265-paired-transport-spec.md)

| Quantity, held-out 24 | Exact span | Gcd of differences | Same-unit interval codes |
| --- | ---: | ---: | ---: |
| Direct `E` | 142,368,408,103,647 | 1 | 142,368,408,103,648 |
| Linear `L` | 177,177,005,215,076 | 2 | 177,177,005,215,077 |
| Quadratic `H` | 157,180,421,822,277 | 1 | 157,180,421,822,278 |

All-32 extrema and gcds are the same. Across the two extremal `H` rows, its increase of `157,180,421,822,277` is offset by a decrease of `66,137,557,232,966` in `L`. Keeping the two channels separate loses that cancellation when selecting each interval. Keeping centered scalar locations chosen on calibration alone requires `205,808,856,829,885` codes for `L` and `170,487,052,992,615` for `H`. The table grants smaller widths calculated from the actual evaluation extrema and is optimistic as a field price.

Here `gcd(2a)=2`, so forming `L/2` directly with public weights is integer-exact for any integral residual. Its code width is `88,588,502,607,539` on these inputs. `H` still needs `157,180,421,822,278` codes and the downstream computation would owe the explicit factor of two. More generally `span(E) ≤ span(L)+span(H)` follows by subtracting the two energy extrema. For any anchor on this same fixed domain, one common field carrying both separate contiguous F44 intervals needs at least `71,184,204,051,825` codes. A normal same-unit recombination needs the original `142,368,408,103,648` codes regardless of anchor. These bounds concern interval codes, so injectivity on a discrete set or a different nonlinear interface has its own requirements. Also `H(x)−H(y) ≡ Σ(x_j−y_j) mod 2`. Held-out rows 8 and 9 have opposite residual-sum parity, which excludes a shared even divisor of the quadratic differences for every integer anchor on this panel. [Exact range and parity replay](../../experiments/stories_b323_anchored_energy.py)

## Strong packet grant

Duplicate the residual in both native rows as in B266. One favorable layout puts `H` and `L` in separate rows of a single energy ciphertext. In the split field, `Z=(m_H·d)² + (m_L·2a)·d` uses two complementary row selectors and one existing tensor, with the linear selector fused into its feature weights. Grant compatible scale and basis placement so both rows share the usual feature fold and original key bank. The public anchor shift, extra plaintext multiplications and temporary buffers still need actual accounting. An ordinary encrypted join would pay a row exchange/add and recover the original F44 width. Centering the two channels or applying the public factor of two must be implemented in the consumer's arithmetic. [B266 two-row layout and costs](266-bgv-row-pair.md) · [BGV batching](https://eprint.iacr.org/2011/277)

| Model | Coefficient bytes recurrent | Common tight bytes recurrent | Common tight bytes with seeded bank |
| --- | ---: | ---: | ---: |
| N4096 B266 direct | 1,376,256 | 1,165,312 | 1,552,384 |
| N4096 anchored, optimistically co-packed | 1,376,256 | 1,165,312 | 1,552,384 |
| N8192 B266 direct | 1,703,936 | 1,437,696 | 2,478,080 |
| N8192 anchored, same-unit co-packed | 1,703,936 | 1,452,032 | 2,502,656 |
| N8192 anchored, granting exact `L/2` | 1,703,936 | 1,437,696 | 2,478,080 |

If the channels require two physical energy ciphertexts, strict F44 adds 49,152 tight recurrent bytes at N4096 or 100,352 at N8192. At N4096 even the strongest anchored packing exceeds B263's modeled tight recurrence of 1,162,240 B. B265 at N8192 measured 1,706,258 serialized bytes and a 14.192 ms median wall transaction. Its common tight estimate is 1,439,744 B. Granting `L/2` preserves B266's nominal 2,048-byte model margin there and adds no anchored packet benefit. This prices ordinary ciphertext and key geometry under B266's first-tensor variance screen. The added row masking, dependent phase, and final nonlinear use are unqualified. B266's rejected clean late-drop evidence stays attached to its original bases. [Measured B265 bundle](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14/summary.json) · [B263 compact baseline](263-sharded-ckks-rms.md)

Close this anchor and fixed same-unit plan. The next discriminating exact test can give an energy-only path its own owner-side factor quantizer alongside the residual path. That would vary the separate arithmetic unit from ingress rather than assume an evaluator-side truncation. Charge the loss of ordinary head multiplexing, the added request frames and keys, and the exact downstream use of both states under the unchanged gates. Keep the B265 transport contract distinct from any stronger normalized successor contract. No native execution, timing, new estimator, or theorem was added in B323.

```sh
python3.12 -B -S -m experiments.stories_b323_anchored_energy --verify
```
