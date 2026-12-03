# Batch 088 restore precision in the two-level shorter CKKS layer

Frozen 2026-12-03 KST at `20a5af9`, before target-ring execution.
The B083 commuted first layer spent two fewer Q levels but failed
precision with affine branches at `S/64`. Keep the ordering and
raise both affine outputs to `S = 2^34`. Use the B087 antiderivative
and its five lower rescale primes. Use one special prime in both
arms, the same pinned pretrained checkpoint and fits, position zero
with its one causal key, and the ordinary stride-one quotient W2.
The comparator is the qualified 20-prime B087 boosted layer.
[Earlier commuted attempt](083-commuting-rms-affine.md) · [Boosted control](087-antiderivative-scale-ladder.md)

At ring degree 32768, use the following complete ordered candidate
Q basis. Both use `P = [4503599627763713]`.

```
140737488486401, 68718428161, 68720459777, 68720066561,
68722032641, 68725309441, 274927845377, 17176854529,
17183408129, 17183932417, 17175674881, 87961108481,
1099876728833, 17173774337, 17186357249, 17186947073,
17172791297, 71468187649
```

The two maps use plaintext scales Q13 and Q7, respectively. The
post-rescale branches have level 12 and level 6 at scale S. Target
the inverse roots at Q12 and `4*Q6`, respectively, to recover the
attention product at S and the complex FFN gate at `4*S`. For a
common exact inverse-root slot value r, the two orders both evaluate
`r*(A*x)`. The proved row difference bounds slot variation on the
same operands. It leaves encoding, arithmetic and independent
ciphertext errors for the experiment. Use the actual level-one
hidden scale to encode W2.
[Lean row commutator](../../Mollu/CommutedRMS.lean) · [Full RNS CKKS](https://eprint.iacr.org/2018/931)

Use two fresh key draws and eight paired tokens per draw, in order
`1,304,340,0,64,128,256,511`. Evaluate sequential then commuted in
the first draw and reverse that order in the second. Lift the
same realized ternary coefficient secret into both bases and
randomize the input ciphertext separately in each. Confirm the
same public input row, distinct packets, stable metadata and
unchanged initial input bytes. Check degree-one, level-zero ordinary
encrypted output at scale S. Retain a maximum complex error of
`5e-4` across all 16,384 physical slots at every checked reference
boundary and the existing original-model gates of 5% aggregate
and 15% worst request. Both arms must qualify before timing.

In the commuted arm measure each energy, inverse root, unnormalized
affine, both joined products, the attention residual, FFN and final
residual. Compare the global values to the pinned fitted reference.
The reference for an unnormalized map uses the actual plaintext
weights with the inverse RMS scalar omitted. Record the difference
between each decoded product and the pointwise product of its two
decoded operands. This local observation separates the product from
the input displacement. Keep the qualified B087 checkpoints for
the sequential side.

Report the actual capped key closure, prepared coefficient bytes,
native serialized input and output, and the exact QP products.
The predicted commuted bank is `2,028,019,902` bytes and the native
round trip `9,962,380` bytes. Qualification includes decryption and
diagnostics. It supplies numerical and storage evidence. A later
timing campaign requires both arms' passed qualification and a
separate paired protocol. Similar distributions and a smaller
QP product alone leave joint security and security equivalence open.
The current deployment addresses the first layer.

## Outcome

The sequential control passed all 16 requests. This commuted profile
passed 14 of 16. Both failures were token 128, with level-zero FFN
errors `5.01063e-4` and `5.37807e-4` against the fixed `5e-4` limit.
Both first appeared after the complex gate. The final errors were
`5.00890e-4` and `5.38028e-4`. Both failing physical positions mapped
to model feature 15. The gate errors on those requests were
`5.81840e-6` and `6.32404e-6`. In contrast to B083, the restored
attention join and residual passed every request. Its maximum
post-residual error was `1.083e-5`; the largest local attention
and FFN join errors were `3.978e-6` and `7.548e-7`, respectively.
The joins compare decoded outputs with products of the decoded
operands. They isolate local evaluator output error from inherited
operand deviations.
[Encrypted observations](../../benchmarks/batch-088-restored-commuted-qualification.json) · [Strict replay](../../benchmarks/batch-088-restored-commuted-replay.json) · [Independent review](../reviews/batch-088-independent.md)

| Quantity | B087 boosted | B088 restored commuted |
| --- | ---: | ---: |
| Native serialized keys | 2,301,707,262 | 2,028,019,902 |
| Key coefficient bytes | 2,301,624,320 | 2,027,945,984 |
| Prepared coefficient bytes | 436,207,616 | 452,984,832 |
| Native request and response bytes | 11,010,988 | 9,962,380 |
| log₂(QP) | 759.412855 | 701.413723 |

The predicted key and wire savings are realized in the tested
objects. The immutable qualification failed and the prepared B090
timing protocol stays gated. The remaining precision issue first
shows at FFN output. B092 tests a structural way to remove unwanted
imaginary components before the complex-step gate.
[Frozen CPU protocol](090-restored-commuted-cpu.md) · [Real projection](092-real-projected-commuted.md)

The construction uses known CKKS scale allocation. Its measured
test isolates the affine/product boundary of this specific layer.
[ELASM](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo) · [EVA](https://doi.org/10.1145/3385412.3386023)

## Reproduction

```sh
mkdir -p .check/b088
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b088/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 088 qualification
python3 -m experiments.stories_restored_commuted_replay --failure --check-current-sources \
  | diff - benchmarks/batch-088-restored-commuted-replay.json
```
