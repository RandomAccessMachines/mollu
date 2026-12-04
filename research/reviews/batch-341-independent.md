# B341 independent review · A learned hidden cross term

Reviewed freeze `bda7264` and result `d7ee4e4`. The independent checker verifies the Optdigits archive and original split digests, with 3,058 fit cases, 765 validation cases and 1,797 held cases. It solves each complete ridge system by fraction-free elimination and checks all 230 rounded validation losses and top-one counts. The diagonal chooses ridge 4. The cross arm chooses zero-based pair `(5,8)` and ridge 1. Its integer weights agree with the original Schur-update result. The independent checker also refits the frozen B336 score-only control and rounds those clear scores to F12. [Frozen design](../batches/341-hidden-cross-classifier-spec.md) · [Exact receipt](../../benchmarks/batch-341-hidden-cross-classifier.json) · [Independent checker](../../experiments/review_b341_hidden_cross.py)

| Held readout | Mean one-hot squared-error sum | Top-one correct |
| --- | ---: | ---: |
| Original F12 | 0.2636956773 | 1,612 |
| Frozen B336 score-only, rounded to F12 | 0.2623406893 | 1,612 |
| Tuned diagonal | 0.2831021116 | 1,616 |
| Diagonal plus one cross | 0.2804665097 | 1,610 |

The cross arm raises loss by 6.90927% and loses two correct predictions versus the strongest held-loss control. Against the tuned diagonal it reduces loss by 0.93097%, below 1%, and loses six correct predictions. Both trained cross and diagonal choices come entirely from validation. The strongest control is selected only for the frozen held comparison among predeclared arms.

Direct evaluation and the squared-sum identity agree across the three exact splits. Over the field, recovering the cross term uses the modular inverse of two. Over the integers the square difference is even. These facts give no free encrypted integer division. On the selected arm both direct and joint sum-last column maps pass the sampled signed F12 contract with the fit-only centers. The maximum centered magnitudes are 4,436, 6,323 and 4,629 on fit, validation and held, against `floor(147457/2)=73728`. The failed utility gate stops the transparent phase experiment. The signed-word tests supply no claim about actual ciphertext phase or representative headroom.

The inherited request-plus-reply geometry independently prices to 22,614,080 B for sparse BGV and 32,436,288 B for CI at N8192 and the intended degree-four score output. Direct cross and the same-form square counts describe the specified coefficient products at their live limbs. An algebraically fused competitor may use whichever exact implementation is cheapest at compatible scale and prefix. These are modeled counts for those paths. The batch supplies no encrypted superiority, security equivalence, or new native timing. [Detailed decision](../batches/341-hidden-cross-classifier.md)

Python 3.12.12 checks ran on Darwin ARM64 under the local CPU allocator. Use the original pinned data archive:

```sh
python3.12 -B -S -m experiments.review_b341_hidden_cross .check/b040/optdigits.zip
python3.12 -B -S -m experiments.stories_b341_hidden_cross_classifier \
  --archive .check/b040/optdigits.zip --verify
```
