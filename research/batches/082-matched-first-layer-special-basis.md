# Batch 082 whole-layer one- and two-prime key banks

Frozen on 2026-12-03 KST at `8083cb2` before implementation or
target-ring qualification. Retain the full Stories260K position-zero
first layer with both original residuals and the fixed Batch 074
fits. Use `N = 32768`, scale `2^34`, the full corrected twenty-prime
Q basis of Batch 081, and the factor-64 scale carry. Both arms compile
the same ordinary diagonal W1/W3 stage and the stronger 64-diagonal
ordinary quotient W2. A single evaluation-key bank within each arm
supplies the actual per-automorphism cap union for all stages. The
control uses `P0 = 4503599627763713`. The candidate uses `P0` and
`P1 = 4503599626321921` throughout. The basis and the native digit
count vary together. Digit width, prepared limb counts, advertised
key modulus, and the realized number of published rows are evidence.
The same secret and initial Q-only input ciphertext serve each pair.
This compares two CKKS deployment parameterizations with different
joint key exposures. Concrete security matching is a separate test.
[Qualified corrected layer](081-composed-layer-qualification.md) · [Earlier basis failure](078-normalization-key-switch-basis.md) · [Balanced W2 control](079-output-residue-quotient.md) · [Lattigo decomposition](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go)

Qualify paired tokens `1,304,340,0,64,128,256,511` under two fresh
key draws. Require complex error at most `5e-4` on all 16,384 physical
slots at each established checkpoint and final output. Both arms
return degree-one, level-zero ordinary output with log scale 34.
Separately, the final error against the original model must be at
most 5% aggregate and 15% worst relative. Record all attempted rows
and let a failure halt progression to timing. Decode and inspect
prefix, FFN and final checkpoint artifacts only in qualification.

If both pass, time four fresh paired key blocks on `(7,53)`,
`(79,137)`, `(193,247)` and `(313,449)` with disjoint one-request
warmups `11,65,129,257` respectively. Alternate the order by block.
Use `GOMAXPROCS=1`, `GOGC=100`. Time from the common encrypted input
through both residuals. Report the predecessor, FFN, encrypted
residual and through-release spans. Through-release includes response
serialization, decryption and ordinary decode. Encryption, keygen,
parameter preparation, raw-output qualification and input fingerprints
belong outside online time. Record allocation, native serialized bank
and wire bytes, and process RSS with its combined-arm scope. Archive
bound execution and process receipts. Without cooperative reservation
all timing is diagnostic. The existing decision threshold is at least
5% lower paired median online time, three of four favorable key blocks,
and 5% lower key or wire bytes with no increase in the other. Trials
use the actual complete layer. Mixed basis and layout scheduling are
separate changes.

## Outcome

Both deployments passed 15 of 16 requests. On draw two, token 128
passed the full physical complex-gate check and first failed after
FFN, at `5.3833e-4` with one P and `5.7005e-4` with two P. The
final residual gave `5.3806e-4` and `5.7028e-4`. This rejects the
frozen qualification for both arms. The timing phase was ineligible.
[Raw qualification](../../benchmarks/batch-082-first-layer-qualification.json) · [Bound process](../../benchmarks/batch-082-first-layer-qual-process.json) · [Independent review](../reviews/batch-082-independent.md)

| Native basis | Realized RNS rows | Serialized key bytes | Prepared coefficient bytes | log₂ largest QP |
| --- | ---: | ---: | ---: | ---: |
| One P | 250 | 2,301,707,262 | 436,207,616 | 749.41282 |
| Two P | 129 | 1,250,996,238 | 486,539,264 | 801.41282 |

The two-P bank saves 45.65% serialized key bytes and adds about
50.3 MB of prepared coefficients. Both native wire contracts cost
10,486,382 request and 524,606 response bytes. The wider modulus and
different key-row transcript leave concrete and joint security open.
The two-P row reduction is established native key decomposition.
The difference is measured storage under a rejected profile.
[Lattigo v6.2.0 gadget evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) · [Full RNS CKKS](https://eprint.iacr.org/2018/931)

## Reproduction

Go 1.25.2 on Darwin ARM64 with the pinned fixture of Batch 074,
one worker and `GOGC=100`. The launcher binds executable, source,
process identity and output hashes. It records an unreserved window.
Key generation and ciphertext randomness are fresh on rerun. The
offline replay checks the specific archived rejection.

```sh
mkdir -p .check/b082
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b082/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 082 qualification
python3 -m experiments.stories_first_layer_basis_replay --failure --check-current-sources \
  | diff - benchmarks/batch-082-first-layer-replay.json
```
