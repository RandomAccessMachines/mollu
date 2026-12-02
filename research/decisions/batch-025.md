# Batch 025 exact BGV matches the attention contract

Packed BGV and BGV with scale-invariant BFV tensoring evaluated
the same score, masked value, and positioned or shifted cache update
as the CKKS control. Both integer paths decoded exact signed numerators.
At the fixed Q/P chain, stock BGV tied CKKS's serialized key bytes.
The scale-invariant variant kept more levels and loaded wider
rotation keys. [Frozen workload](../batches/025-bgv-attention.md)

| Evaluator | Score / value Q levels | Serialized evaluation keys | Output check |
| --- | --- | ---: | --- |
| CKKS with terminal rescale | 2 / 0 | 14,945,670 B | Max complex error 4.44e-8 |
| CKKS with lazy terminal mask | 2 / 1 | 14,945,670 B | Max complex error 4.32e-8 |
| Stock BGV | 2 / 1 | 14,945,670 B | Exact at denominators 256 and 4096 |
| BGV with BFV tensoring | 3 / 3 | 23,597,910 B | Exact at denominators 256 and 4096 |

The optimized CKKS control skips its final mask rescale and
keeps scale approximately `2^76`; this fits the tested release
contract. A downstream layer that requires scale `2^38` must
account for normalization. BGV's modular scales are separate from
the public interpretation of output numerators. Its exact
scale-one mask needs no extra rescale. Both schemes retain the same
level-3 cache geometry. The stock BGV path removes no whole level
against the optimized CKKS control on this segment. The fourth
row's increase in serialized keys is about 58%.

At the declared input bounds, the saturated score and value
numerators reach 576 and 50,688. The usual `T=65537` would decode the
positive value as −14,849. The exact prime search gives `T=114689`,
which supports full batching and represents both signs. The BGV
implementation repeats the logical pattern on one batching row
and keeps the other row zero. Both modes passed 72 contraction
evaluations and 312 checks of complete 8,192-slot ciphertext
decryptions, including saturation and cache checks.
[Exact range and finite differences](../../benchmarks/batch-025-integer-envelope.json)

Executing the 255th finite difference gives 51,018 modulo 114,689
for both the unsigned byte interval and the signed byte interval.
Independent review reproduced the difference by a binomial sum,
checked the sampler and full-lane contracts, and verified all 18
enclosing Go subtests in the raw record.
Together with the fixed degree bound in the specification, this
rules out single-word exact rounded rescaling below eight
multiplication layers. Delaying public denominators is viable for
this contracted attention segment. A later private quantization
boundary needs a different circuit or representation. The next
candidate carries an encrypted parity tag through an integer weighted
reduction and spends one tag bit to perform exact floor-by-two.
Compare both its packed and separate-ciphertext versions against
CKKS supplied the same tag.

These are correctness and storage observations. Runtime, external
memory, and a security-normalized deployment comparison remain
open. The runs used macOS ARM64, Go 1.25.2 and Lattigo v6.2.0.
[Raw correctness logs](../../benchmarks/batch-025-encrypted-macos-arm64.jsonl)

```sh
python3 -m experiments.bgv_attention | diff - benchmarks/batch-025-integer-envelope.json
(cd experiments/ckks && GOMAXPROCS=2 go test -json -p=2 -count=1 \
  -run '^TestBatch025(BGVAttention|CKKSMaskControl)$')
```
