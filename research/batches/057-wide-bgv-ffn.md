# Batch 057 two-residue BGV precision screen

Protocol frozen on 2026-12-03 KST at `4301e4a` before encrypted
observations. The exact central-factorial program, quantization,
output centers, weights and model gates come from Batch 055. The
trial uses the same first pretrained Stories260K feed-forward
block and the same Batch 054 held-out positions. Use the first 32
held-out rows on each of three fresh independent keys per lane and
profile. Expand to all 256 held-out positions only if every first
request is exact. Separate symmetric encryption under each lane's
owned key is the only client cryptographic input. The CKKS control
is the passing degree-eight blocked real-output Batch 056 arm.
[Frozen integer program](../decisions/batch-055.md) · [CKKS control](../decisions/batch-056.md)

## Arithmetic and geometry

Use two independent BGV batching primes `166951923053936641` and
`166951923054542849`. At `N=8192`, each of the two BGV SIMD rows
uses 16 queries and 256 padded feature columns in feature-major
order. The original 64-feature input repeats in the four blocks;
gate and up each use the matching optimized cyclic 64-diagonal
map. The down map uses the three active hidden blocks and matching
rotation-based collapse. Evaluate the same exact modular polynomial
in both profiles. With `V=G²`, `W=V²`, use
`H=U·(a0+a1 G+a2 V+a4 W+W(a6 V+a8 W))`. This takes four
relinearized products over four serial multiplicative levels.
Combine same-level weighted terms before bringing in available
higher-level terms. Match their exact BGV scales. Charge all actual
RNS levels and the capped key union. Compute linear branches from
the shared input with hoisted BSGS. Independent integer stages use
the quantized weights, the rational monomial coefficients compiled
from the held-fixed factorial basis, and wide modular products.
The client checks all 2,048 recovered output coordinates per
request against integer CRT reconstruction with the frozen centers.

Use the twelfth downward batching prime below `2^61` for the
common `q0`. This gives generous single-limb headroom and keeps it
outside the prefix of Lattigo's private multiplication basis. For
the standard rescaled profile use four remaining log-size requests
of 32 and auxiliary size request 24. End at level zero. As a
retained-prefix control, use the stock scale-invariant multiplication
with two additional log-size requests of 60 and auxiliary size
request 32. Keep all three Q limbs through the down map first. If
that map passes, test ordinary BGV rescaling of a copy to two
and then one exit limb. Set its initial BGV scale to `−Q mod T`
to make same-level scale-invariant powers use the same scale.
Use ordinary symmetric key generation and the default error and
ternary distributions. Require exact `QP < 2^214` in both
profiles. The threshold is a screening budget from a public
ordinary-LWE table. Joint security and normalized deployment
security remain separate questions.
[Bossuat et al., Table 5.2](https://cic.iacr.org/p/1/4/26/pdf) · [Kim, Polyakov and Zucca](https://eprint.iacr.org/2021/204)

For each lane and key record fresh level-zero encryption of zero
and the request vector, the same request at its full input level,
both maps, four nonlinear products, and the down-map output.
Record all-slot mismatch counts and the centered coefficient phase
residual against a separately encoded clear polynomial at the same
scale. Continue diagnostic stages after a finite residue mismatch
so the first failing stage stays visible. Metadata and API failures
remain errors. Verify final serialization size and, if output is
exact, its native round trip and CRT reconstruction.

## Exact stopping rule

At level zero the pinned decoder first multiplies the phase by T
and centers modulo q. In coefficient coordinates write the
unnormalized phase as `M + T E` and let `k = floor((M + T E +
floor(q/2))/q)`. Its centered representative equals `M + T E −
k q`. For coprime T and q, exact decoding before the invertible
mod-T scale and batching transform holds exactly when T divides k.
Prove this equivalence and the zero-message positive-wrap case
`0 < E < T`, `T < q`, and `q < 2*T*E` in Lean. Instantiate a
nonzero witness at the actual T values and allowable 61-bit q
range. The witness bounds uniform correctness of fresh standard
encoding within this range and error support. Evaluated terminal
errors can have a different law and require checks at the actual
operation boundary. An exact per-coefficient wrap check on fresh
zero must agree with the stock decoder.
[Lattigo v6.2.0 encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

Freeze a separate support-collision claim before proving it. If
`q < 2*T*E < q+T`, the canonical plaintext coefficient `2*T*E−q`
lies strictly between zero and T. Its phase with error `−E`
equals the zero-message phase with error `+E` modulo q after
multiplication by T. With coprime T and q, identical masks and
the other coefficients fixed, these commitments give identical
ciphertext coefficients. No single-ciphertext decoder can be
uniformly exact on both support points. Instantiate at the frozen
wide q0 for each plaintext prime. This is a worst-case result for
the full coefficient domain and the stated error support.

Report the observed branch where exactness first fails and the
conditional wire sizes for 1, 2 and 3 exit limbs. Stop a failing
profile before latency measurement. A background-shared CPU run
supports correctness and bytes only. If a profile returns exact
outputs and improves the endpoint cost, require a separate paired
comparison with the strongest CKKS control before any performance
claim. Greater Q/P, terminal rerandomization, a different decoder,
client-assisted recovery, and other plaintext encodings require a
separate experiment.
