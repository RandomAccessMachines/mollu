# Batch 118 · Server preparation of a gap gadget

Frozen on 2026-12-03 KST at `33a7430` before generating any of
this batch's ciphertexts. Replace just the first prepared power
in the Batch 117 guarded cubic. Its other two power banks and
its eight lookup results are shared by all comparisons.

The evaluator receives the Batch 117 short LWE of the raw gap
and one full-mask GLWE encrypting the quantized gap `G` as the
constant `2^34 G`. This start deliberately makes prequantized
`G` available as one scalar ciphertext. It does not establish
encrypted QK-to-gap production. Compare four arms.

1. Fresh balanced radix-1024 digits with the existing `11×3` gadget.
2. Fresh balanced digits with a `10×3` gadget.
3. A single server gadget for `G`, using `10×3`.
4. Two server gadgets with the same `10×3` gadget. Allow a redundant
   low digit instead of requiring the discontinuous balanced carry.

For arm 3, multiply the input by the three public ratios `H_j/2^34`.
The body row then has phase `H_j G + e_j`. Independently apply a
public GGSW of the ring secret to each scaled row for the mask
row, whose target phase is `H_j G s`. Use `9×5` for that switch.
This is the rank-one scheme-switching step of existing circuit
bootstrapping. Scaling rows from a common input correlates `e_j`.

For arm 4 set `D = G − 1024 h`. Obtain `h` from a single eight-lane
blind rotation of the coarse input. Its positive chart is `G + 10240`
and uses the six public lanes `H_j h, 1024 H_j h` at `j=0,1,2`.
Quantize `h` by the nearest coarse address with ties toward positive
infinity. Move each lane to the constant term, round both torus GLWE
components by the ring degree and sum the eleven keyed Trace folds.
Apply each secret multiplication after the high or low row is assembled.
Use `8×6` Trace keys. Any chosen integer `h` represents the exact `G`
when paired with `D`. Away from a chart wrap, `|D| ≤ 512+|G−G_addr|`.
The paired `1024 H_j h` lanes avoid multiplying the error of an
extracted high row by 1024. They carry their own correlated error.

Use the two fresh key draws and the six Batch 117 probes extended
by `G=−513, −512, 511, 512` in that order. The server GLWE uses
the existing independent Gaussian GLWE sampler at `2^-50` torus.
Keep the degree, blind-rotation bank, lookup cutoffs and plaintext
reference fixed. Both controls share the same realized higher powers
with both candidates. Warm up on a disjoint `G=17` for each arm and
rotate order across probes and draws. Record setup and input bytes,
added key bytes, online preparation, shared lookup and cubic work.
Trusted decryption, integer quotient diagnostics and serialization
are outside online timing. Local process CPU times are diagnostic.

A candidate must preserve the coarse address contract and all 1,024
even coefficients at the first and final cubic stage on every probe
to qualify this cut. Publish every failure including row residuals.
A top-row decode is insufficient. Relative to arm 2, arm 3 isolates
the cost and error of the wide operand. Arm 4 tests whether a redundant
carry saves issuance and restores the guarded output after accounting
for its extra rotation and key bank. The prepared square and cube,
encrypted value application and joint RLWE/LWE security remain open.

[Multi-output circuit bootstrapping](https://eprint.iacr.org/2024/323) ·
[FFT and integer circuit bootstrapping](https://eprint.iacr.org/2024/1318) ·
[Full-domain bootstrapping and digit decomposition](https://eprint.iacr.org/2023/645)

## Outcome

Both fresh arms retained every even coefficient at the first
and final stages in all 20 packets. The single server-issued
wide gadget retained coefficient zero in nine final packets
and missed at least one even coefficient in all twenty.
The redundant arm passed neither the final constant nor the
full even contract. Its chart wrapped four times on the two
largest positive gap inputs. The declared `|D|` bound applies
inside the positive chart, where the redundant arm also
failed all 16 packets. Batch 119 corrects the chart and
uses matched fresh wide and redundant controls to localize
the failure.

The scalar input was 32,784 serialized bytes against
393,280 bytes for a fresh first-power pair. The measured wide
arm requires an additional 327,712-byte scheme-switch key.
The redundant arm adds 2,163,128 bytes of Trace keys. The local
medians for issuing either fresh pair were about 1.96 ms.
Server preparation was 0.460 ms for the wide gadget and
33.844 ms for the redundant pair. These replacements failed
the output contract at their measured costs. The experiment
still uses prepared square and cube and counts neither input
gap formation nor encrypted values.
[Raw](../../benchmarks/batch-118-server-gap-raw.json) ·
[Replay](../../benchmarks/batch-118-server-gap-replay.json)
