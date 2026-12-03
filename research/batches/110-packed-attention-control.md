# Batch 110 encrypted CKKS attention continuation control

Frozen on 2026-12-03 KST at `f587356` before running the
encrypted continuation. Extend the passing tuned stock Batch
105 gate to include the same prepared unary value interface,
encrypted value product and head sum as Batch 109. Use the
same nine held-out pairs and the same individually rounded
unary inputs at denominator `2^13` in both experiments.
[Tuned gate](105-packed-odd-gap-gate.md) · [Integer comparator](109-modular-value.md)

Use the frozen odd degree-47 polynomial vector, Q19 gap
input at the Batch 105 tuned scale, the exact B089 Q/P chain
and N=32768. Pass the high-precision archived gap normalized
by each head's public radius. Encode unary state directly as
its difference and mean under the common secret at Q13 and
Q12 respectively. The mean and difference are efficient public
linear layout preparation when both token states are still
at input issuance. If starting from encrypted unary operands,
their addition and subtraction are also needed in both paths.
The difference scale is the exact Q13 factor so the product
returns to scale `2^34` at Q12. Add the mean and sum eight
head blocks by three rotations. No independent decryption,
refresh or new randomness occurs between the gate and the fold.

Index the physical CKKS slots as `lane + 8·feature + 512·head`,
repeating that 4,096-slot period four times. Use two fresh key
draws, each with one packet of eight distinct pairs and one
packet repeating the ninth pair, one disjoint warmup packet,
and opposite measured packet order by draw. Prepare all public
fixtures and encode and encrypt inputs outside the online
timer. Accept only degree-one Q12 output at scale `2^34` in
the ordinary batched representation. Compare all decoded
complex slots against the complete model output at `5e-4`.
Account for the Q19 relinearization cap, three Q12 rotation
keys, actual serialized bytes, and online process CPU and
allocations. The operation is an attention cut with prepared
projected unary states. Measured timings are diagnostic under
the local process configuration. Input preparation and joint
security are separate comparison obligations.

## Outcome

The four measured packets at two fresh keys passed the complete
complex feature and metadata gates. The maximum observed error is
`2.89962944e-4` across every physical slot and the outputs have
degree one, Q12 and scale `2^34`. The diagnostic CPU median is
`2.709849 s` per encrypted attention packet, with times from
`2.706101` to `2.736058 s`. Online allocation was about 281–282
decimal MB per packet. Each packet charges 14 ciphertext products,
12 relinearizations, 15 rescales and three head rotations. The
serialized bank is `506480638` bytes and the encrypted output
is `6816254` bytes. Unsupported lineage in the first local launch
was corrected to follow the actual B102 → B097 → B089 digest
path before any key generation or measurements.
[Raw observations](../../benchmarks/batch-110-packed-attention-raw.json) · [Exact archive replay](../../benchmarks/batch-110-packed-attention-replay.json)

Batch 109 reaches the same 64-feature prepared-input cut with a
median `41.738 ms` in three smaller plaintext fields and sampled
error `3.13405016e-4`. Its inputs start after lookup and field
conversion, while the CKKS timer includes the polynomial gate.
The ring degree, output representation, key exposures, and
reusable output budget differ. The result prices a feasible modular
arithmetic continuation and the complete stock CKKS cut. To compare
end to end still requires a charged working lookup handoff into
the three fields, the following encrypted consumer, and appropriate
security and precision contracts.
[Modular continuation](109-modular-value.md)

```sh
mkdir -p .check/b110
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b110/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
  MOLLU_B110_B089=../../benchmarks/batch-089-two-token-lut.json \
  MOLLU_B110_B097=../../benchmarks/batch-097-interleaved-cubic-fixture.json \
  MOLLU_B110_B102=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B110_B109=../../benchmarks/batch-109-modular-value-fixture.json \
  MOLLU_B110_RECEIPT=../../.check/b110/fresh-next.json \
  ../../.check/b110/quantized.test -test.v -test.run '^TestBatch110PackedAttention$')
python3 -m experiments.stories_packed_attention \
  --raw .check/b110/fresh-next.json --binary .check/b110/quantized.test
python3 -m experiments.stories_packed_attention \
  --verify benchmarks/batch-110-packed-attention-replay.json
```
