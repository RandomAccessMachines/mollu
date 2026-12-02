# Batch 081 encrypted layer with normalized square-prime scales

After the square-prime predecessor passes Batch 080, test its
complete encrypted layer before timing any new layout. Freeze the
two changed square primes, the existing factor-64 carry and the
Batch 075 eight-token qualification. Both arms receive the same raw
embedding encryption, actual normalized prefix, same degree-eight
fit and ordinary final FFN residual addition. Use the original
diagonal and odd-stride down schedules to isolate the change in
the predecessor. The final output has the original `2^34` scale,
degree one and level zero. Check the actual predecessor and down
stages against the full fitted circuit on all physical slots.
[Original composition contract](075-first-encrypted-layer.md) · [Qualified predecessor](080-normalizer-square-primes.md)

This is a qualification experiment. The stronger output-residue
quotient belongs in both arms of the next timed comparison. Apply
the existing `5e-4` complex bound and 5% aggregate and 15% worst
relative model gates. Record the realized bank and wire sizes
separately. A pass licenses a later comparison of full-layer
deployment with the strengthened ordinary control.

## Decision

Both layouts pass all eight encrypted requests from the actual raw
embedding. The encrypted prefix operates under the same secret and
shares its incoming ciphertext and realized key material within each
pair. The largest pre-FFN normalization error is `1.441e-5`. Peak
full-physical final complex errors are `4.820e-4` for diagonal and
`3.607e-4` for odd stride, both within `5e-4`. Final original-model
relative errors are about `0.574%` aggregate and `3.95%` worst for both
arms. This includes token 340, which defeated the original clear fit.

The composed plans have 2,326,874,942 and 2,377,210,558 serialized
key bytes. Wire bytes tie at 10,486,382 for the request and 524,606
for the response. Shared high-cap predecessor keys account for the
loss of the standalone FFN storage advantage. Qualification decodes
every physical intermediate checkpoint. Its recorded durations
include that work and are unsuitable for a latency comparison. The
public first-token census is wider than the eight encrypted requests.
Multi-token layer execution, joint related-key security and uniform
decoded accuracy stay open.
[Raw qualification](../../benchmarks/batch-081-first-layer-qualification.json) · [Replayed gates and sizes](../../benchmarks/batch-081-first-layer-replay.json) · [Independent review](../reviews/batches-078-081-independent.md)

The corrected one-P predecessor alone needs 2,296,463,910 bytes
in the same serializer. At the same wire shape, a suffix-only
change which retains this bank can save at most 30,411,032 bytes
against the old composed diagonal arm. That is `1.307%` even if
every suffix-only key disappears. Thus the original 5% storage
target requires a change to the precursor bank or the wire. The
output-residue quotient is still useful for both layouts, and
the corrected schedule gives a new basis on which to test the
smaller two-P precursor bank. Count its separate public exposure.
[Corrected prefix inventory](../../benchmarks/batch-080-first-layer-prefix.json) · [Two-P key contrast](../../benchmarks/batch-078-first-layer-prefix.json)

~~~sh
mkdir -p .check/b081
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b081/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 081 qualification
python3 -m experiments.stories_first_layer_replay 081 --check-current-sources
~~~
