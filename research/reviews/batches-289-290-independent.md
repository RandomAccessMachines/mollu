# Independent review · Batches 289–290

B289’s two-factor cosine schedule improves the zero-mask intermediate error and fails the frozen inverse gate. B290 reproduces the two factor checkpoints and establishes that scalar coefficient rounding alone cannot explain the observed discrepancy on these fixed powers. The evidence supports closing this schedule before fresh encryption.

## B289 · Paired native scalar circuit

I inspected compiled source `fd0b331100820bf8698eb4c7dde3a7a609a6e1a4` and the native artifact archived at `188b1bc0540901ec00d5298ec660836a0354a326` with SHA-256 `da70c392ca17cbca114a7fd863d60f68c4805dedcc29e39372cec0365c5b95dc`. Both arms receive the same zero-mask ciphertext under the same evaluator and the same deserialized Q13/P0 key. The driver checks the paired input bytes before and after execution. The trace checks NTT and degree metadata and zero mask at every checkpoint. The strong stock control agrees with the native EvalMod wrapper and its reported trace equals the selected B285 stock trace. [Frozen contract](../batches/289-factor-product-spec.md) · [Driver](../../experiments/quantized/stories_b289_factor_product_test.go) · [Native artifact](../../benchmarks/batch-289-factor-product-raw.json)

The two factors reach Q9 at scales \(2^{19}\) and \(Tq_9/2^{19}\), with \(T^8=Fq_6q_7^2q_8^4\). Native multiplication relinearizes before dropping \(q_9\). The next stored checkpoint is Q8 at scale \(T\), so its \(8.46738\times10^{-6}\) local error includes both the product and rescale. The factor checkpoints already have local errors of \(2.76912\times10^{-4}\) and \(6.87420\times10^{-4}\). The independently evaluated terminal errors against \(8/\sqrt{9+7e}\) are 88.27402106253 at stock slot 19 and 0.34507429190 at factored slot 8, both above \(5\times10^{-4}\). The factored sine peak exceeds \(41/64\). The final ciphertext still reaches Q1 at scale \(2^{33}\). [Native scalar circuit and replay](../batches/289-factor-product.md)

I independently multiplied the two rational factors in the monomial basis of \(T_2(x)\) and converted the difference back by subtracting its leading Chebyshev term repeatedly. The sum of absolute differences is approximately \(7.442513\times10^{-14}\), as archived. The bound is for real \(x\in[-1,1]\). Three ideal double angles keep its added sine perturbation below \(4.77\times10^{-12}\) on the B277 chart. B289’s replay uses the derivative of the exact chart inverse. I separately used interval Horner on the derivative of the exact F40 fit, partitioning \([-41/64,41/64]\) into 128 equal rational intervals. Its derivative is bounded above in absolute value by \(115751005628706714541895208734236879921915115/5575186299632655785383929568162090376495104 < 20.762\). Thus the factor fit also adds less than \(10^{-10}\) through the exact F40 polynomial on that ideal real chart. This bound omits ciphertext arithmetic and the native readouts extend beyond its guard. [Exact replay and factor manifest](../../experiments/replay_b289_factor_product.py) · [F40 coefficients](../../benchmarks/batch-272-fused-inverse.json)

The expanded coefficient count is \(14\cdot2\cdot15\cdot16384\cdot8=55{,}050{,}240\) bytes, from 14 rows, two components and 15 Q/P limbs. The realized seeded serialization is 27,527,296 bytes. Both paths use this one object. Its `uses` field is caller-supplied and does not count relinearizations. The stock and factored pre-angle product and rescale counts are derived from the pinned evaluator's power and giant-step schedules. Neither key bytes nor those counts measure process residency or latency. [Key receipt](../../benchmarks/batch-289-factor-product-raw.json) · [Pinned giant-step and terminal rescale code](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L104-L246)

## B290 · Rounded factor reconstruction

I inspected `233d25e4db7ede0e502551bff0dbe7c707c11940` against the contract frozen at `36a4b6ab63c7dfabcb8bd282fab0a72813e5d344`. The exact difference calculation preserves the stored integer powers and uses the odd-prime centered division \(\lfloor(w+\lfloor q/2\rfloor)/q\rfloor\). With rounded baby numerators \(b_i\) and the stored numerators \(U,V\) for \(T_4,T_8\), direct expansion with exact divisions gives

\[
\frac{b_0UV}{q_{12}q_{11}q_{10}}+\frac{b_1V+b_2U}{q_{11}q_{10}}+\frac{b_3}{q_{10}}.
\]

The four local residue numerators have subsequent weights \(UV/(q_{11}q_{10}),V/q_{10},U/q_{10},1\). Converting to decoded units divides by the specific factor scale. The source checks centered integer representatives before and after the drops and reconciles these terms coefficientwise with the rounded result. The effect maxima are separate over the observed slots. Their signs and phases can cancel. The baseline for the joint error is the exact scalar coefficients on the same reconstructed integer powers. [Frozen attribution contract](../batches/290-factor-attribution-spec.md) · [Directed replay](../../experiments/stories_b290_factor_attribution.py)

Using the archive’s integer scalar multipliers, I independently reconstructed the powers and factors with separate positive and wraparound sums for each negacyclic coefficient. I applied rounded quotients using Euclidean `divmod` and decoded the ring words via an 82-digit trigonometric series. The maximum discrepancies from the archived checkpoints were \(4.35065\times10^{-16}\) and \(4.05010\times10^{-16}\), within \(10^{-8}\). Expanding the displayed exact divisions on the same stored powers missed by \(2.65819\times10^{-4}\) at left slot 18 and \(7.28488\times10^{-4}\) at right slot 10. The published directed bounds establish both decisions. The right Q12 drop leaves a scale about 5,498.57 and its residual passes through both \(U\) and \(V\). The left upper Q11 drop leaves about 19,299.92 and passes through \(V\). This explains the archived branch-local discrepancy for the transparent case. [Directed receipt](../../benchmarks/batch-290-factor-attribution.json) · [Native inverse rejection](../batches/290-factor-attribution.md)

## Reproduction and scope

Both commands passed locally with Python 3.12.12 on macOS arm64. The native evidence in this review comes from source inspection and the archived execution. Fresh native validation, timing and Lean checks are outside this review. B290's receipt SHA-256 is `bd493f22916a156e105616c65ce6e3ad5df5bf11da0abcb5754f39ed4e1eada3`.

```sh
python3.12 -B experiments/replay_b289_factor_product.py --verify
python3.12 -B -m experiments.stories_b290_factor_attribution --verify
```

The algebra is an identity and the centered arithmetic attribution concerns the archived transparent subring. Error-bearing phases and matched cryptographic security remain open. Lattigo supplies the polynomial decomposition and key switching, and the factor identity uses ordinary Chebyshev composition. Neither batch establishes a novel FHE primitive, an accurate branch arrangement, an encrypted performance improvement, or a lower bound for a different arrangement.
