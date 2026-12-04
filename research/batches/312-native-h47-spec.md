# Batch 312 · Native H47 with a retained score and square basis

Frozen December 4, 2026 KST from
`ae2f4ca4ef6da9adeeae8a01ef11a547024bdef3`, using the
[exact H47 selection freeze](312-ci-precision-headroom-spec.md)
at `b74984e`. Execute precisely one native candidate with input scale
`2^47`, N=4096 full CI real slots and ordered Q
`(288230376150876161,557057,709314416096919553,17592185438209,17592186028033)`.
Use the two old layer drops, at `17592186028033` then `17592185438209`,
yielding hidden level three and score level two. Keep P empty, the old
samplers, and zero evaluation keys. The B310 public square center is
5069736 and the B305 original score centers are
`(518,312,259,203,1209,201,322,410,352,589)`. Use contrast
`score[0]−score[1]`, restoring the public offset 206 at the score
scale. The exact directed public bound selects the limbs. Whether
the fresh native arithmetic has enough precision is a separate test.

Project copies of the ten score ciphertexts to level one by retaining
their original coefficient words and scale, with no rounded drop.
Perform the ordinary degree-eight tensor square on the live level-two
contrast. Subtract the public center rounded to one integer at the
exact rational physical square scale. Retain the usual 128-bit rounded
square scale metadata. Send the centered square at level two in its own
tight frame, with no final rescale. The integer output contract restores
the center at trusted decode. Expected tight input, original reply
and square frame bytes are 14,811,168, 1,996,832 and 635,936. Check their
actual frame sizes, same-run round trip, precise level, degree, slots,
ordinary NTT and field units, and absence of aliasing in coefficient
storage.

Use four fresh independent keys on the original B301 mixed corpus,
plus two on the separate B303 warmup fixture. Execute warmup draws
then mixed draws, exactly once each. Use the existing pinned mixed
and warmup input digests. Hidden, original live and projected scores,
and restored contrast all require finite complex error at most
0.25 and correct integer rounding. Square output requires finite
complex error strictly below 0.5 and correct integer rounding.
Preserve each numerical refusal and its first failed endpoint.
An implementation mismatch invalidates the native test. Authored
evidence does not qualify another profile or trigger a parameter
retry.

Export all observed contrast and square complex slots, precise
scale tags and private-test centered phase diagnostics after the
complete encrypted graph. Store phase integers as exact decimal
words and no keys, ciphertext components or encryption randomness.
Use an independent integer negacyclic square to check the actual
center subtraction and normalized modular phase at the retained
basis, plus the quotient vector. Compare error of the exact
complex square of the measured native contrast with error after
the complete square operation. All such outcomes are specific to
the fixed public fixtures and sampled masks and do not certify
uniform precision.

Use the repository allocator for a one-worker correctness job
with GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=2200MiB. Record actual
bytes and executable hashes. Native performance, matched security,
arbitrary-packet precision and substitutable downstream encrypted
semantics are separate obligations.
[B310 rejected profile](310-retuned-ci-square-spec.md) ·
[B311 split before the terminal drop](311-ci-square-rescale-spec.md)
