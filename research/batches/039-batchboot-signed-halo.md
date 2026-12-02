# Batch 039 coefficient-packed signed affine, activation and affine

Frozen 2026-12-03 KST. The input, both affine maps, activation,
and eight-word output are the Batch 036 graph. Use the 16 fixed
inputs in order and repeat that sequence to reach 64 queries.
Compare complete online evaluation on one packed ciphertext at
each width. Integer outputs must agree exactly after nearest-word
decoding. Check the CKKS complex error against the 0.25 gate.
[Batch 036 fixture](../../benchmarks/batch-036-signed-activation-exact.json)

The candidate places each input in a block of 22 consecutive
coefficients, repeating its eight words. The clear filter is
`sum(w[i] * X^(-i), i=0..7)` modulo `X^2048+1`. Keep offsets
0 through 14 for the first affine, apply the centered folded
five-bit lookup, and keep offsets 0 through 7 for the second
affine. Add public bias on those offsets. Coefficient shifts
act on both ciphertext components with the negacyclic wrap
sign. The first affine remains under the input key. The second
runs under the bootstrap destination key and terminates there.
Account for the return key and switch separately before making
any claim about repeated refresh. The bootstrap and repacking
still process all 2,048 positions at both widths.

Use the pinned BatchBoot archive with the centered lookup,
explicit identity copy for zero rotation, and initialized tau
samples. Use full torus masks, an OS randomness source, 42
strictly positive gaps uniformly in `{1,…,15}` for the binary
source key, and an independent uniform weight-512 destination
key. The source and destination error scales are `2^-17` and
`2^-53` in torus units. Pad each gap to two radix-four digits
and the tail to five. Issue seven independently sampled
spectra per digit, with the ordinary zero-displacement branch
shared with its identical public tau-side use. Provision only
the 11 automorphism keys consumed by the repacker. These
choices define an experimental bank. Security of the confined
source support and joint evaluation-key transcript remains a
separate gate.

Use the optimized Batch 036 packed CKKS graph with its shared
degree-17 activation. Record offline issuance, client work,
the three online stages, consumed bank and ciphertext bytes,
and whole-process peak memory. Count padding, repacking and all
resident spectra. Measure reused-bank evaluation on fresh
ciphertexts after a warmup. Treat unreserved CPU observations
as diagnostic. The profiles differ in cryptographic assumptions,
so passing both arithmetic gates permits an engineering screen
and leaves equivalent-security deployment unresolved. A slower
or larger result rejects this profile for the shallow circuit.
[BatchBoot artifact and paper](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao)

The original CKKS Batch 036 scale of `2^31` failed the wider
query gate. Preserve that failure. The separately fixed
fallback uses `2^34` and five nominal 34-bit working primes
with the same ring degree, 36-bit first prime, 34-bit auxiliary
prime, graph, fixture, and error cutoff. Its measured values
have their own modulus and security profile.
