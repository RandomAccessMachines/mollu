# Batch 313 independent review

Retained BGV passed the frozen joint target against qualified CI H47.
For the complete fresh-client encrypted classifier and square, BGV
took **44.97% less paired median wall time** and used **34.47% fewer
tight packet bytes**. All twelve eligible pairs favored BGV. The
conclusion covers this fixed input contract on the reserved CPU run.

## Boundary and arithmetic

I reviewed freeze `21f5394b101f4ee59a2246feb2bc9f7486088d65` and
clean compiled source `f6db6d68a1747d3ba73bf4fe690b1725c89bb4d6`.
Both arms prepare public weights, frame descriptors, parameters and
serial workspaces once. BGV also prepares the public canonical root
table. The measured transaction uses fresh symmetric keys and fresh
input and retained release codec bindings. It includes encode and
encryption, pack/open of the request and both responses, both learned
layers, same-tag projection of the original scores, the encrypted
contrast and square, and client decryption and integer recovery.
The final driver keeps BGV's root lookup online and moves its
verification-only complex readout outside the span. Both decoders
reuse one fresh retained binding for their two output levels.
Hidden and live-contrast decoding, hashes and other correctness
diagnostics are outside the timer.

BGV applies the B309 field tags, restores the signed original
contrast under its current tag, and uses the same retained two-limb basis
for its ordinary tensor. CI applies the B312 physical offset words and
undropped three-limb square with its own frame tag. Both original
score responses use copy-and-restrict while preserving their live tags. The square
remains encrypted through the server boundary. Field recovery in A
and rounded real recovery in B give the same intended integer square.
A further live encrypted consumer would need suitable semantics for
each representation. Computing the square from already released
scores addresses a separate release-only contract.

I independently checked both profiles, four qualification pins,
immutable public-plan hashes, ordered frame and decoder bases,
and actual packet lengths. The warmup and timed rows share the
expected source across arms, with no feature overlap between those
two fixtures. The alternating order, key-uniqueness attestations,
client ordinals and distinct recorded frame digests satisfy the protocol. The
twelve pairs vary fresh client material on fixed inputs. All 48
requests passed the hidden, original score, contrast and square gates.
BGV's recorded errors are exactly zero, including the native field
gate and recovered integer square. CI's largest square errors are
0.0441041291 on warmups and 0.0266126320 on timed inputs. Both are
below 0.5, and all rounded outputs agree. I independently recomputed
the trained integer targets and the recorded complex error witnesses.

## Timed and wire results

| Quantity | Retained BGV | Retained CI H47 |
|---|---:|---:|
| Median full wall time | 84.897708 ms | 154.425416 ms |
| Median process CPU | 85.006500 ms | 154.645500 ms |
| Median cumulative allocation | 65,306,448 B | 133,304,360 B |
| Total GC cycles in 12 measured requests | 13 | 31 |
| Tight request | 9,699,360 B | 14,811,168 B |
| Tight original scores | 1,280,032 B | 1,996,832 B |
| Tight square | 451,616 B | 635,936 B |
| Complete framed bytes | 11,431,008 B | 17,443,936 B |
| One-time recorded public preparation | 20.473209 ms | 6.188417 ms |

An independent exact paired calculation gives wall median A/B ratio
`6462079903292493/11742716520061375` (0.5503053652) and median difference
−69.051313 ms. Ratios range from 0.524180 to 0.557937 with inclusive
quartiles 0.540631, 0.550305 and 0.554232. The AB and BA medians are
0.545026 and 0.552938. Median paired CPU ratio is 0.550392 with
difference −69.132500 ms. The actual byte delta is −6,012,928 B.
These descriptive pair statistics pass the frozen 0.95 median,
twelve-block direction and wire gates.

| Block | Order | A/B wall ratio | A minus B wall (ms) |
|---:|:---:|---:|---:|
| 0 | AB | 0.524180 | −78.680667 |
| 1 | BA | 0.545911 | −70.835292 |
| 2 | AB | 0.538345 | −71.932625 |
| 3 | BA | 0.557937 | −66.903250 |
| 4 | AB | 0.548659 | −69.126834 |
| 5 | BA | 0.555155 | −68.728291 |
| 6 | AB | 0.557539 | −68.058793 |
| 7 | BA | 0.551952 | −68.703917 |
| 8 | AB | 0.552973 | −68.975792 |
| 9 | BA | 0.534144 | −73.568958 |
| 10 | AB | 0.541393 | −71.044958 |
| 11 | BA | 0.553925 | −68.852332 |

Encoding and encryption medians are 41.062 versus 70.541 ms, and
release medians are 1.547 versus 20.469 ms. The whole successor stage
is 0.523 versus 0.852 ms. Much of the measured advantage occurs
outside the square itself. The stock CI decoder reconstructs centered
polynomial coefficients over its retained CRT moduli before slot
decoding. The release receipt combines that work, decryption,
decoding and rounding, so it does not identify their individual
latency contributions.

## Eligibility and limits

UUID `75e18104-5dbd-4cad-855c-d44b91488cf8` is the first started,
complete and eligible campaign. I independently matched the manifest
and completion digests, actual command/source/executable, PIDs and
elapsed interval. The cooperative reservation includes the recorded
Prune acknowledgment and covers the actual execution. The observer
successfully parsed all six process samples with no sampled competitor
and maximum covered gap 2.115681354 s. Launch-to-exit span is
7.722044791 s. Sampled monitoring leaves gaps between observations.
The worker ran Go 1.25.2 on Darwin arm64 with GOMAXPROCS=1, GOGC=100
and GOMEMLIMIT=2200MiB. Numerical refusals would close this series,
and the verifier rejects an incomplete or mismatched execution.

The fixed-width packet and keyless timing advantage is scoped to
these native bases and this complete operator chain. BGV and H47
expose approximately 147.456 and 224.387 bits of Q respectively,
with different rings and empty evaluation-key banks. Matched security
remains unresolved. Cumulative allocations, in-process transfers and sampled
precision give no peak-memory, network or uniform guarantee.
H48 and the modeled lower-degree CI route with fresh relinearization
keys remain distinct unqualified comparisons.

```sh
bundle=benchmarks/batch-313-keyless-continued-client/75e18104-5dbd-4cad-855c-d44b91488cf8
python3.12 -B -S -m experiments.replay_b313_live_square "$bundle" --verify-summary --require-eligible
python3.12 -B -S -m unittest experiments.test_b313_live_square experiments.test_b304_dense_fresh_client
```

Both replay flags and all fourteen focused Python tests passed.
Campaign SHA-256 is
`696c275203609f39712272bc3be5a3a1ae287a57d6936ff0e38ab0a82ac7aac0`.
This review used independent fixture arithmetic, exact paired
statistics and the archived bound execution.

[Frozen protocol](../batches/313-keyless-continued-client-spec.md) ·
[Bound campaign](../../benchmarks/batch-313-keyless-continued-client/75e18104-5dbd-4cad-855c-d44b91488cf8/) ·
[BGV scope](batch-308-309-independent.md) ·
[CI scope](batch-312-independent.md)
