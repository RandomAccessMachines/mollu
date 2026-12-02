# Batch 080 set the inverse-root argument scale with the removed primes

Freeze a narrow follow-up to the failed special-basis comparison.
The rotation sums return the squared embedding at scale
`S²/q_square`. Interpreting it as the normalized Chebyshev argument
multiplies the scale by `64*radius`. In the failed profile this
gives roughly `4.16*S` and `5.12*S`. The larger input scale makes
high powers expensive to align with small coefficients in a
Paterson–Stockmeyer evaluation. This is a plausible source of the
failure. Increasing the special basis alone failed both norms.
[Scale transport](076-scale-balanced-first-layer.md) · [Special-basis result](078-normalization-key-switch-basis.md)

Keep the first and second positive energy intervals, the degree-ten
fits and the factor-64 output transport. Change only the corresponding
removed square primes, at indices 19 and 12 respectively, to
`71468187649` and `87961108481`. These are the nearest primes congruent
to one modulo `65536` to `2^34 * 64 * radius` for radii `0.065` and
`0.08`. Their resulting log2 argument scales are approximately
`34.00000138` and `33.99999708`. Use the original one-prime special
basis. Key issuance changes with the Q primes. No ciphertext or
key identity comparison is implied between different bases.

Evaluate the actual encrypted predecessor at the eight frozen
probe tokens with two independent draws. The endpoint is the level-six
Q-only handoff and every earlier fitted checkpoint at the same
`5e-4` physical accuracy gate. Compare to the archived one-P probe
at the previous square moduli. Record every execution and retain
failures. This is a precision experiment, with runtime and security
comparison outside the measured claim. If it fails, the next
discriminating intervention is a scalar inverse-root schedule with
explicit integer coefficient lifts or a lower-degree fit at the same
model error gate, measured independently of the FFN.

## Reproduction

Use the prepared [Batch 074 composition fixture](074-first-layer-refit.md)
and a fresh receipt path. The precision driver records numeric gate
failures and continues to the remaining requests. Its process status
and per-request `pass` fields have separate meanings.
[Backend runner](../../experiments/quantized/stories_first_layer_square_primes_test.go)

```sh
mkdir -p .check/b080
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b080/quantized.test)
src=experiments/quantized
basis_digest=$(cat "$src"/stories_first_layer_square_primes_test.go "$src"/stories_first_layer_wide_p_test.go \
  "$src"/stories_first_layer_prefix_test.go "$src"/stories_first_layer_campaign_test.go \
  "$src"/stories_ffn_inherited_test.go "$src"/stories_ffn_inherited_campaign_test.go \
  "$src"/stories_ffn_ckks_test.go "$src"/stories_ffn_real_ci_test.go "$src"/circuit_ckks_test.go \
  "$src"/go.mod "$src"/go.sum | shasum -a 256 | cut -d' ' -f1)
GOMAXPROCS=1 GOGC=100 MOLLU_B080_SOURCE_REVISION=$(git rev-parse HEAD) \
  MOLLU_B080_SOURCE_SHA256=$basis_digest \
  MOLLU_STORIES_FFN_FIXTURE="$PWD/.check/b075/composition-fixture.json" \
  MOLLU_B080_RECEIPT="$PWD/.check/b080/target-prefix.json" \
  .check/b080/quantized.test -test.run '^TestBatch080FirstLayerSquarePrimes$' -test.v
```

## Result

All sixteen requests passed every checkpoint, with two independent
secrets and all 16,384 physical slots checked for each of the six
stages. The previous one-P profile in Batch 078 qualified zero of
sixteen on the same clear inputs. The test checked the realized
normalized argument log scales `34.00000137584168` and
`33.999997076281495`, and the nominal level-six Q-only handoff at
log scale 34. The old and new encrypted runs use separate draws.
[Raw square-prime observations](../../benchmarks/batch-080-first-layer-prefix.json) · [Archived one-P control](../../benchmarks/batch-078-first-layer-prefix.json)

| Checkpoint | Old square primes, max error | Aligned square primes, max error |
| --- | ---: | ---: |
| Attention energy coordinate | 4.489e-6 | 1.838e-5 |
| Attention normalized | 2.489e-3 | 1.583e-5 |
| Attention residual | 3.347e-4 | 3.338e-6 |
| FFN energy coordinate | 2.350e-4 | 2.114e-5 |
| FFN normalized | 1.657e-2 | 1.409e-5 |
| Q-only handoff in semantic units | 1.657e-2 | 1.409e-5 |

The realized predecessor bank occupies `2,296,463,910` serialized
bytes and the prepared attention diagonals use `251,658,240`
coefficient bytes. Those counts agree with the archived one-P
control. The longer square primes add approximately 4.412 bits
to the Q product. The first seven Q limbs retain the existing
FFN basis. The evidence qualifies the encrypted predecessor for
composition on these inputs. End-to-end precision, performance,
related-key security and broader input coverage remain open.
