# B258 proof target · Unit scale after a delayed square

Frozen 2026-12-04 KST after the independent B258 arithmetic review and before formal development. In the supported ordinary BGV delayed-square schedule, a residual at a public modular scale `s` squares to scale `s²`. A single ordinary rescale using dropped prime `d` changes this to `s² / d` in the plaintext field. Unit scale in that order requires `s² = d` because the dropped prime is nonzero in the field. At `t = 14,155,777` and `d = 549,755,486,209`, the dropped prime is `1,730,637` modulo `t`. The Euler witness is `d^(t/2) = −1` modulo `t`, with integer floor division in the exponent.

Freeze `Mollu.BGVSquareScale.no_unit_square_scale_split_field`. For every `s : ZMod 14155777`, prove `s ^ 2 ≠ (549755486209 : ZMod 14155777)`. Check primality and the modular witness within Lean. Use the existing Mathlib version of Euler's criterion and the repository axiom policy. The theorem applies to one field and the declared square-then-drop scale rule. Other output scales, earlier drops, different bases, and realized ciphertext error are separate questions.

[Frozen ordinary square and rescale](258-late-bgv-square-spec.md) · [Pinned native scale convention](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1363)
