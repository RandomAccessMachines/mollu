# Batch 075 actual encrypted position-zero transformer layer

Freeze the circuit and measurement contract at `39bd0d3` while the
public Batch 074 gate is running. Start from one symmetric encryption
of the raw 64-feature token embedding repeated in ordinary CKKS
slots. Each arm evaluates the complete position-zero first transformer
layer. A single causal key per head gives exactly unit softmax weight.
Compose value-head repetition, the value weights, the output map,
and the first normalization weights into one public matrix. The
encrypted stages are first RMS norm, public attention matrix,
attention residual, second RMS norm, FFN, and FFN residual. The
second learned norm weights belong to W1 and W3. Both arms use the
same normalization approximations and the same degree-eight fit.
The evaluated FFN receives the actual degree-one predecessor under
the same secret and keeps ordinary slot addressing at its output.
[Model semantics and pinned data](073-first-token-domain.md) · [Gate and normalization](074-first-layer-refit.md) · [Diagonal and odd-stride inputs](072-odd-stride-ordinary-output.md)

Use standard CKKS at ring degree 32,768, scale `2^34`, one P prime
4503599627763713, and these ordered Q primes.

```
140737488486401 17179672577 17180262401 17179410433 17180393473
17181442049 17183014913 17176854529 17183408129 17183932417
17175674881 17174691841 17185570817 17173774337 17186357249
17186947073 17172791297 17172594689 17187667969 17188126721
```

The shared predecessor spends six levels per RMSNorm. These comprise
the square, four levels of the pinned polynomial evaluator, and the
last multiply. Expressing the mean and Chebyshev radius in the scale
of the accumulated sum avoids a separate public multiplication and
rescale. The attention matrix spends one prime. The predecessor starts
at level 19, the first residual is at level 12, and the suffix starts
at level 6. The original six-level FFN ends at level zero. Drop the
attention residual to that prefix and add it as the ordinary-slot
successor. There is no output refresh or client reconstruction during
evaluation. The observed QP size is approximately 745 bits. Joint
related-key security and full multi-token attention are separate.

Prepare independent diagonal and odd-stride suffixes using the same
first seven Q primes. Each deployment counts the union of the actual
predecessor and suffix Galois keys by element and maximum required
cap, together with its relin key. Use the same realized key material
where the required cap matches. Serialize or count the actual bank,
and report the full input/output ciphertext byte sizes. Attribute
preparation time and allocation separately from evaluation. The
scientific outcome concerns the full layer, not a measured suffix
substituted for the full endpoint.

Qualify both arms on token IDs `1,304,340,0,64,128,256,511` at every
recorded stage, including normalized energy, unweighted normalized
features, the attention residual, the FFN output, and its encrypted
residual successor. Require maximum complex error at most `5e-4`
at each observed stage relative to the clear fitted circuit, exact
input digests for both arms, and level-zero degree-one ordinary-tag
output with default scale. Separately apply the 5% aggregate and
15% per-token original model gates to the final result. A failure
terminates qualification before timing.

Run four fresh paired key blocks on `(7,53), (79,137), (193,247),
(313,449)` and one disjoint warmup per block from `11,65,129,257`.
Reverse arm order every block, start from identical encryption within
each pair, and use one Go worker and GOGC 100. Count time from the
shared encrypted input until the final ciphertext and separately
through response serialization, decryption and decode. Record
stage time, allocations, owned bank bytes and wire size. Capturing
trusted intermediate values happens in qualification. Preserve raw
run receipts and process observations. Without a verified cooperative
reservation, treat timing as diagnostic. Predeclare an improvement
of at least 5% paired median time, at least three favorable key
blocks, and at least 5% lower stored keys or wire, with no increase
in the other. Preserve component savings and diluted end-to-end
results separately if the full layer misses this decision threshold.

## Decision

Both arms computed the encrypted circuit through the first selected
token, BOS, and failed the precision gate. The first normalized
energy had maximum error `3.890e-6`. The next checkpoint, the
unweighted attention-normalized vector, reached `0.043814` and was
the earliest failure. The shared prefix errors match between
the two arms because they share the required realized keys and
the same raw encryption. The fitted clear computation passes the
gate. The qualification failure therefore directs attention to
the native inverse-root evaluation and following ciphertext
product. Performance collection stopped before the timed roster.

The realized key bank for the whole cut is 2,326,874,942 bytes for
diagonal and 2,377,210,558 bytes for odd stride. This is about
2.16% more serialized material for odd stride in the composed
plan. The high-cap predecessor already contains the ordinary FFN
projection rotations. The standalone saving from Batch 072 cannot
be added to this union. The request and response sizes tie in the
observed executions. These sizes come from the failed qualification
and describe the issued plans.
[Stage replay and cap inventory](../../benchmarks/batch-075-first-layer-replay.json) · [Independent localization](../reviews/batches-074-075-independent.md)

The generic runner records the process and the expected nonzero
exit. Use [the prepared fixture](074-first-layer-refit.md#decision).

~~~sh
mkdir -p .check/b075
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b075/quantized.test)
python3 -m experiments.run_stories_ffn_inherited 075 qualification
python3 -m experiments.stories_first_layer_replay 075 --failure --check-current-sources
~~~
