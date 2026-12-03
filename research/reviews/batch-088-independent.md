# Batch 088 independent review

## Algebra and realized profile geometry

The exact commutation uses two public linear maps. The learned
feature weights of each RMSNorm are incorporated into its next map,
and the inverse root is a common scalar over the 64 repeated input
features in the clear reference. The same scalar can multiply the
input or the mapped output. The existing Lean row theorem supplies
the exact difference and a weighted bound when the scalar varies
across the same slot operands. The executable test must establish
how close those operands and the CKKS product are to the intended
phase. [Frozen specification](../batches/088-restored-commuted-layer.md) ·
[Lean row theorem](../../Mollu/CommutedRMS.lean)

On all eight public fixture inputs my independent binary64 calculation
reproduced the attention product, attention residual and packed FFN
gate to `2.23e-16`. The Go observer decodes the two operands of each
commuted product and compares the product ciphertext with their
pointwise product in the full physical orbit. The attention product
is checked before it becomes the residual in place. This diagnostic
measures product displacement on the realized operands. The separate
global checkpoints include inherited operand error. [Restored schedule](../../experiments/quantized/stories_restored_commuted_rms_test.go) ·
[Qualification observer](../../experiments/quantized/stories_restored_commuted_layer_test.go)

With input scale `S`, encoding either unnormalized map at its
removed prime gives affine outputs at `S`. They occupy level 12
for attention and level 6 for W1/W3. The two inverse-root targets
are `Q12 = 1,099,876,728,833` and `4*Q6 = 1,099,711,381,508`.
Relative to the corresponding root scales in Batch 083, their
ratios are `1.000000178697` and `0.999998569696`. I checked both
new primes independently by trial division and verified their
`1 mod 65536` split condition. Multiplying both branches and
rescaling by the indexed prime returns `S` for the attention
product and `4*S` for the gate. The level-five gate then uses the
same lower primes and scale as the boosted Batch 087 comparator,
including the antiderivative's hidden scale and final W2 plaintext
scale. The commutation preserves the reduced depth of Batch 083.
The affine scales, lower ladder and Q basis have changed since
that failed run. [Earlier diagnostic](batch-083-independent.md) ·
[Matched ladder](batch-087-independent.md)

The consumer demands follow the actual operation levels. In the
candidate, the first RMS rotations need level 16 and the attention
transform needs level 13. These cover every W1/W3 and W2
rotation within the width-eight BSGS set. The suffix still uses one
conjugation at level 1 and two output folds at level 0. The first
square sets the relinearization cap at 17. The sequential control
uses the same Galois labels with six RMS caps at 18 and a relin cap
at 19. Applying the native one-P geometry to these caps gives the
following exact byte counts. [Independent replay](../../experiments/stories_restored_commuted_replay.py)

| One-P plan | RNS rows | Coefficient key bytes | Serialized key bytes | Prepared coefficient bytes | Max log₂(QP) | Native round trip bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Sequential | 250 | 2,301,624,320 | 2,301,707,262 | 436,207,616 | 759.412854519 | 11,010,988 |
| Commuted | 236 | 2,027,945,984 | 2,028,019,902 | 452,984,832 | 701.413722522 | 9,962,380 |

The commuted request is 9,437,774 bytes and both responses are
524,606 bytes. The request reduction includes 32 removed bytes of
native per-limb length metadata along with the removed coefficient
payload. The prepared payload increases by 16,777,216 bytes
because W1/W3 moves up one Q level. The full multiplication
schedules share the declared functional output. The prepared
footprint and native writer count are distinct from resident RSS
and runtime. Joint security and security equivalence remain open.

## Qualification outcome

The bound process recorded all 16 plaintext pairs and 32 separately
encrypted packets under two fresh coefficient-secret draws. The
sequential control passed 16/16 and the commuted schedule passed
14/16. All candidate checkpoints before level-zero FFN passed.
Token 128 first failed at FFN in both draws and still failed after
the residual. Its worst physical slots, 9615 and 3343, both represent
feature 15 modulo 64. The frozen `5e-4` gate rejects the full
commuted configuration. [Raw qualification](../../benchmarks/batch-088-restored-commuted-qualification.json) ·
[Bound process](../../benchmarks/batch-088-restored-commuted-qual-process.json)

| Token 128, commuted arm | Draw 0 | Draw 1 |
| --- | ---: | ---: |
| Complex gate max error | 5.8184e−6 | 6.3240e−6 |
| Level-zero FFN max error | 5.0106e−4 | 5.3781e−4 |
| Final max error | 5.0089e−4 | 5.3803e−4 |

Across all 16 candidate samples, the largest global attention
residual error was `1.08283e-5`. The largest local attention and FFN
join maxima were `3.97767e-6` and `7.54807e-7`, with largest RMS
values `4.53455e-7` and `1.13620e-7`. These observations localize the
tolerance crossings to the FFN suffix after a passing complex gate.
The local errors measure the products on their actual decoded
inputs. They leave open how inherited gate error and the separate
activation and down-map operations contribute to the final errors.
The commuted maximum original-model relative error was 3.94104%
and its aggregate was 0.57407% over all 16 samples. Both model gates
passed while quality on all physical slots failed.

The realized key caps, native serialized bytes, prepared counts,
packet sizes and exact integer `QP` values agree with the table in
both draws. The candidate has 11.89% fewer serialized key bytes and
9.52% fewer round-trip bytes, conditional on deploying the rejected
profile. Batch 090 remains blocked on the frozen qualification.
[Evidence replay](../../benchmarks/batch-088-restored-commuted-replay.json) ·
[Timing disposition](batch-090-independent.md)

I replayed the bound process on macOS 27.2.1 ARM64 with Python
3.12.10. The replay checks the Go 1.25.2 source and executable digest,
exact packet and key closure, per-sample boundary levels and scales,
and separate per-arm gates. I matched all 32 original-model energy
denominators to the pinned public fixture. A synthetic schema check
accepted a complete nominal receipt and a finite rejected outcome.
Eight malformed evidence cases were rejected. The encrypted campaign
executed once in the recorded process.

~~~sh
set -o pipefail
python3 -m experiments.stories_restored_commuted_replay --failure --check-current-sources \
  | diff - benchmarks/batch-088-restored-commuted-replay.json
~~~
