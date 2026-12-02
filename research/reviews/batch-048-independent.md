# Batch 048 independent review

The degree-4,096 BGV path returned exact scores through both encrypted
layers and used 10,052,044 serialized bytes for 512 queries. Both
qualifying same-degree CKKS controls used 14,247,372 bytes. In the
diagnostic comparison, BGV's paired median complete-time ratios were
0.599957 against standard CKKS and 0.606661 against real CI-CKKS. All
four key blocks favored BGV. The experiment establishes a smaller
physical deployment and lower diagnostic latency against the passing
controls. It leaves worst-case BGV precision and concrete security
open.
[Frozen protocol](../batches/048-half-degree-columns.md) ·
[Raw comparison](../../benchmarks/batch-048-half-ring-comparison-m1max.json)

## Parameters and failed controls

I checked primality, distinctness, exact products and NTT congruence
from the raw profiles. All half-degree Q primes are 1 modulo 16,384
and all realized top products are strictly below `2^106`. P is
empty. BGV's T=147,457 splits the degree-4,096 message ring and
the smaller client message ring. The accepted BGV Q product is
`81129638408408593701538410889217`. The two accepted CKKS profiles
use the same ordered Q list `[288230376150876161, 8273921, 33538049]`
with product `79981383708164721765699418144769`. They drop one limb
after each layer and retain the first prime. BGV keeps both input
limbs through both layers and drops the second at release.
[Pilot primes and metadata](../../benchmarks/batch-048-half-ring-pilot-m1max.json) ·
[Stronger pilot](../../benchmarks/batch-048-half-ring-stronger-pilot-m1max.json) ·
[Go profiles](../../experiments/quantized/two_stage_half_ring_test.go)

The BGV-104 pilot preserves the hidden words and misses the final
gate, with maximum raw error 537,064. Its footprint equals BGV-106.
The fixed-scale standard CKKS profile with the exact BGV-106 Q list
has a sufficient ideal centered radius of 131,071 raw units for the
archived output envelope and misses the sampled final gate at 1.982.
Both two-prime CKKS early-drop controls have a sufficient ideal radius
of 103,563, the same wire size as BGV and final errors up to 75.94 and
347.25. That rules out insufficient ideal centered width as the sole
explanation for these failures. Their actual post-drop hidden errors
reach 0.112 and 0.2503, respectively, and can propagate through the
second square. Exact error attribution remains open. The passing
three-prime, two-drop profiles use input scale `83·2^22` and have
ideal final radius 91,315, above the archived 87,599 radius. They use
fewer bytes than the passing early-drop-only three-prime controls.
[Negative and passing screens](../../benchmarks/batch-048-half-ring-stronger-pilot-m1max.json) ·
[Frozen model output bounds](../../benchmarks/batch-046-learned-two-stage-model.json)

## Paired receipt and physical costs

I matched the model and fixture hashes, the ABDC, BCAD, CDBA, DACB
order, all 16 warmups and all 32 timed observations. Every gate passes.
Within each key block the two 512-image groups are the same across
arms. Groups are separate from the half-degree pilot and were used in
the previous larger-degree batch. Keys and input masks are regenerated
per arm and block. The four key blocks are the independent units.
One-thread Go 1.25.2 observations on M1 Max remain diagnostic without
an eligible host reservation.
[Raw fixture and order evidence](../../benchmarks/batch-048-half-ring-comparison-m1max.json) ·
[Scored cohort archive](../../benchmarks/batch-047-columns-fixture.json)

| Path | Complete median ms | Server stages median ms | Setup median ms | Request bytes | Response bytes | Max raw complex error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| BGV-106 at N=4,096 | 25.204 | 12.371 | 11.799 | 8,409,984 | 1,642,060 | 0 |
| Standard CKKS, two drops, at N=4,096 | 41.755 | 20.585 | 2.049 | 12,605,312 | 1,642,060 | 0.055399 |
| Real CI-CKKS, two drops, at N=4,096 | 41.537 | 21.249 | 2.012 | 12,605,312 | 1,642,060 | 0.190473 |
| Standard CKKS-120 at N=8,192 | 57.284 | 29.399 | 1.691 | 16,798,592 | 3,280,460 | 0.177436 |

I recomputed the eight paired ratios from each counterparty's raw
timings. Median paired differences are −16.660 ms, −16.469 ms and
−32.113 ms against the three controls in table order. The third median
ratio is 0.439495 and describes a cross-degree physical comparison.
All comparisons exceed the 5% practical latency threshold in the
diagnostic analysis, with lower medians in all four key blocks. At
equal degree the largest time differences are in input preparation and
the first server stage. CKKS performs both three-limb input work and
an extra early drop. BGV setup is higher and outside the complete
interval. Its complete interval includes quantization, packing,
encryption, evaluation and rounded client release. Setup has its own
timer, the diagnostic hidden decode follows the complete interval,
and physical network transport falls outside the experiment.
[Paired ratios and stage attribution](../../benchmarks/batch-048-half-ring-comparison.json) ·
[Common timing boundary](../../experiments/quantized/two_stage_columns_test.go)

For N=4,096, an RNS limb carries 32,768 coefficient bytes plus
its serialized length field. All half-degree arms return ten degree-four
one-limb ciphertexts with identical serialized response sizes. BGV
saves 4,195,328 bytes against each same-degree control, exactly one
input limb across the 64 two-component ciphertexts. This is 29.45%
of the CKKS request-plus-response sizes. All four evaluation banks
are empty. The 49.94% reduction against the larger standard CKKS
profile includes the degree reduction. The receipts count serialization
size and sample-loop allocation churn. RSS and network timing are open.
[Byte counts](../../benchmarks/batch-048-half-ring-comparison.json) ·
[Physical shape and timing validator](../../experiments/two_stage_column_compare.py)

## Security, scope and decision

The client codec projects the *decrypted phase*, with a
full-degree secret, masks, errors and server tensor coefficients. The
scope of the Batch 047 projection and degree-four arithmetic results
therefore still applies. At N=4,096 the existing bounded-sampler
envelope needs about 135.76 input bits before lowering. The BGV-106
modulus falls short of that sufficient bound, leaving its observed
exactness sampled.
The reduction in physical degree leaves the learned function and
release contract unchanged. The strong comparison pertains to this
two-stage classifier, its keyless evaluator and its terminal release.
[Codec and projection tests](../../experiments/quantized/two_stage_column_codec_test.go) ·
[Prior conditional bounds and exact algebra](batch-047-independent.md)

The standard arms sample independent symmetric masks and bounded
Gaussian errors under an IID ternary secret, using the same nominal
error parameters `σ=3.2`, bound `19.2`, and ternary nonzero
probability `2/3`. Each request exposes 64 ordinary ring samples with
one common target secret. The tested two timed requests and one warmup
use 192 such samples per key block. Subsequent ciphertexts are
deterministic functions of those samples. The release design keeps
decryption and decoded error feedback with the client. The paths have
no public key, relinearization rows, automorphism rows or P exposure.
The two accepted standard bases are different, so this comparison
has no exact same-ring divisible-modulus reduction between them. The
real CI control has its own ring assumption.
[Sampling path](../../experiments/quantized/two_stage_columns_test.go) ·
[Realized samplers and bases](../../benchmarks/batch-048-half-ring-comparison-m1max.json)

As an ordinary scalar-LWE cross-check, I passed the exact products
through the local primal and dual routines at nominal `σ=3.2`,
secret standard deviation `sqrt(2/3)` and scalar sample cap `2N`.
The standard N=4,096 profiles share the local raw estimates
131.97 and 139.59 classical BDGL16 bits. The corresponding block
sizes are 341 and 367. The ordinary N=8,192 control's local estimates
are 251.80 and 267.90 bits under the same model convention. These
numbers illustrate the limits of the 106-bit ceiling and the
importance of distinguishing physical comparisons from security
equivalence. The coarse scalar model ignores ring correlations and
its estimates are sensitive to attack and cost choices. The published
table and the local result supply screening evidence only.
[Local screening code](../../experiments/lattice_security_audit.py) ·
[Bossuat et al., Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

Retain the half-degree CPU result as a sampled diagnostic advantage
over the strongest qualifying keyless CKKS controls in the screen.
The operative difference is preservation of the output contract at
one fewer input limb, with both arms returning one limb at the same
degree. The exact no-wrap, cross-ring security and general algorithm
claims remain separate. The BGV and CKKS operations and scalar feature
batching build on existing methods.
[Feature-column precedent](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[Batch 047 equal-footprint decision](batch-047-independent.md)

## Replay and review scope

This review used separate source and receipt checks, exact modular and
serialization calculations, and lightweight local estimator calls.
The experiment's run records supply the encrypted measurements.

```sh
python3 -m experiments.two_stage_column_compare \
  benchmarks/batch-048-half-ring-comparison-m1max.json \
  | diff - benchmarks/batch-048-half-ring-comparison.json
```
