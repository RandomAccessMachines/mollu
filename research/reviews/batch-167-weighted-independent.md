# Independent review of the B167 weighted experiment

The reviewer reconstructed the original eight P47 polynomials
over dyadic rationals and spot-evaluated the identities at six
signed and endpoint arguments. The exact split agrees with
Lattigo's Chebyshev factorization. Binary64 coefficient export
contributes at most `1.925e-18` on `[-1,1]` before CKKS rounding.
The depth schedule depends on native target scales. The pilot
checked the realized power levels and the high/low products.
The measured cap differs by one Q prime at the input. The
result supplies no lower bound on optimum depth.

The reviewer independently checked the worker revision, receipt
and binary digests, the four AB/BA blocks, five input ciphertexts
per packet, terminal Galois key equality, and 2,048 scalar output
coordinates at Q0 and scale `2^34`. All sixteen packet and warmup
gates passed. The measured products and rescalings agree with
the archived operation traces. The estimate for a tighter
Paterson–Stockmeyer split specifies a different implementation.
The median paired wall ratio was 1.084919. CPU ratios were
greater than one in both order strata. The source-level stage
timing includes the realized scale checks, so product counts
explain the direction without isolating every measured millisecond.

Key payload, serialized public bank, requests, replies and
allocation volume are distinct. The weighted arm uses 17,302,752
fewer serialized key bytes. Its coefficient geometry saves
17,301,504 B. The request saves 262,160 serialized bytes and
the reply size is unchanged. The independent disposition is
a useful measured storage tradeoff, with the composed incumbent
retained for latency. The same public fixtures and private
secret per block do not establish comparative security. The
final ciphertext also leaves no level for normalization until
both arms are provisioned with a shared successor budget.
[Exact and native evidence](../../benchmarks/batch-167-weighted-projection-replay.json) ·
[Method](../batches/167-weighted-value.md)
