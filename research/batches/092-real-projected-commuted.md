# Batch 092 real projection before the short complex-step FFN

Frozen on 2026-12-03 KST after inspecting Batch 088 and before
executing this profile. Both failing Batch 088 tokens reach an
accurate complex gate. Their first failed checkpoint is after the
antiderivative and W2. The short gate's inherited slot deviations
are larger than the B087 sequential gate's, and imaginary deviation
in an operand intended to be real can be amplified by the final
imaginary extraction. Test removal of that leakage in the two exact
real inputs to the complex FFN gate. This batch changes the circuit
while retaining the entire fitted output contract.
[B088 failure and operand measurements](088-restored-commuted-layer.md)

Keep the B088 short Q/P basis, both output scales, exact soft fits,
attention join and ordinary quotient W2. At level 7 conjugate and
add the attention-residual prefix. Retag the sum at twice its scale
to obtain the real component in the exact slot model. Apply the
original W1/W3 transform with this input. The affine output now has
scale `2*S` at level 6. Evaluate the FFN inverse root at Q6, then
apply the same real projection to reach scale `2*Q6`. A product and
its existing Q6 rescale give the required gate scale `4*S`. Both
projected operands have real clear targets. The equality
`A(Re(x)) * Re(r) = A(x) * r` holds on that real domain.
For an approximate complex operand, the
projection discards its imaginary component and introduces a noise
term from conjugation. Charge those two conjugations and their
additions. The cap-7 conjugation key also covers the existing W2
consumer. The scale of the unprojected inverse-root computation is
four times smaller than B088, so its real error may increase.
No additional product, Q level, or conversion changes the interface.
[Lean exact row semantics](../../Mollu/CommutedRMS.lean) · [Pinned native conjugation](https://github.com/tuneinsight/lattigo/tree/v6.2.0/schemes/ckks)

Compare to the unchanged B087 boosted 20-prime layer at N=32768.
Use the B088 two-draw, eight-token roster, with the same public input
row and separately randomized packets sharing one realized secret
across arms per draw. In addition, once per draw evaluate B088 on
the projected arm's exact same token-128 ciphertext using the same
short key bank. The original witness is diagnostic. Its success is
not an acceptance condition. Record the decoded imaginary maximum
before/after each real projection, global actual gate/FFN errors,
each local affine join and the full original-model error. Retain all
frozen global gates including `5e-4` on every checked full-slot
boundary; both primary arms must qualify before timing.

## Conditional CPU phase

If they qualify, use the distinct token/warmup roster, alternate
within-draw order and diagnostic thresholds of [Batch 090](090-restored-commuted-cpu.md).
The executable and source must be identical to the passed B092
qualification. Repeat all final accuracy checks outside both paired
timers. Preserve all time and resource labels of the B090 protocol.
A diagnostic time result may show a useful lower-cost first layer.
Security equivalence and a complete multi-layer model remain separate.

## Outcome

Both arms passed all 16 qualification requests. Their maximum final
physical errors were `2.354e-4` for the sequential arm and `2.828e-4`
for the short arm. Both satisfied the `5e-4` contract. For the two
same-ciphertext token-128 witnesses, projection reduced final error
from `4.115e-4` and `6.865e-4` to `1.993e-4` and `2.828e-4`. One
unprojected witness failed. The maximum unwanted imaginary component
fell on every request at both sites. The maxima across requests
fell from `9.532e-6` to `1.568e-6` at the affine input and from
`1.691e-5` to `9.349e-8` at the inverse root. This is sampled
attribution for the combined two projections and new root scale.
[Qualification](../../benchmarks/batch-092-projected-commuted-qualification.json) · [Independent verification](../reviews/batch-092-independent.md)

All 12 timed pairs across four fresh key draws passed the final
accuracy gate and favored the candidate. The median paired CPU
ratio was `0.888886` and the wall ratio was `0.888960`, both about
11.1% lower. CPU ratios ranged from `0.886433` to `0.894413`, with
a median paired difference of −550.18 ms. First-arm strata each
contain six pairs and have CPU ratios `0.888886` and `0.889120`.
The unreserved window ranks these two implementations diagnostically.
The timed region uses server evaluation alone, and the independent
verification checks accurate completions after both timers.
[Timing observations](../../benchmarks/batch-092-projected-commuted-timing.json) · [Bound process record](../../benchmarks/batch-092-projected-commuted-timing-process.json) · [Paired replay](../../benchmarks/batch-092-projected-commuted-replay.json)

| Quantity | B087 boosted | B092 projected commuted |
| --- | ---: | ---: |
| Median process CPU per request | 4.950 s | 4.403 s |
| Maximum physical error in timed requests | 2.0595e−4 | 2.7052e−4 |
| Serialized evaluation keys | 2,301,707,262 B | 2,062,624,254 B |
| Key coefficient payload | 2,301,624,320 B | 2,062,548,992 B |
| Prepared coefficient payload | 436,207,616 B | 452,984,832 B |
| Native request plus response | 11,010,988 B | 9,962,380 B |
| Median request allocation churn | 383,150,744 B | 368,458,904 B |
| log₂(QP) | 759.412855 | 701.413723 |

The cap-7 key adds 34,604,352 serialized bytes relative to B088.
The new profile still saves 10.39% serialized keys and 9.52% wire
against the qualified control. RSS reached 8,489,304,064 bytes for
the combined process across both banks and both classes of operation.
The serialized savings do not establish a per-arm resident-memory
reduction. Qualified precision here concerns the sampled pretrained
first layer. A full decoder, a reserved timing run, security
equivalence and uniform numerical precision remain separate.

## Reproduction

```sh
mkdir -p .check/b092
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b092/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 092 qualification
# Use the fresh passed qualification.json from the printed UUID directory.
python3 -m experiments.run_stories_ffn_inherited 092 timing --qualification path/to/qualification.json
python3 -m experiments.stories_projected_commuted_replay --check-current-sources \
  --timing benchmarks/batch-092-projected-commuted-timing.json \
  --timing-process benchmarks/batch-092-projected-commuted-timing-process.json \
  | diff - benchmarks/batch-092-projected-commuted-replay.json
```
