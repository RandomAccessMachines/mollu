# Batch 177 · Qualify the delayed dot in the complete first block

Frozen 2026-12-03 KST after B176 at `b116094`. Keep the exact
B174 modulus chains, sample roster, trained coefficients, slot map,
projection, skip, RMS, MLP, and all gates. Keep the composed control
unchanged. The shared-power path retains the product scale through its
three dot rotations and additions, then rescales once to the same Q18
gap consumed by the same polynomial and value projection. Provision
all three dot keys at Q19 for both arms and reuse the same realized keys
where caps agree. Keep both relinearization levels and the rest of
both deployed banks as in B174. Check every charged serialized key and
reuse each realized skip. Other ingress ciphertexts have the same clear
projection semantics at their existing arm-specific levels and scales.

Start with one fresh pilot block. Require both normalized-gap errors
at most 1e-5, occupied complex fitted layer error at most 2e-3, and the
rest of the original B174 metadata and accuracy checks on the actual
encrypted first block. Exit with a retained receipt on failure. Do not
repeat the pilot to replace a numerical result.

After a passing pilot use four fresh paired key blocks in
AB/BA/AB/BA order. Use 32 B132 two-token requests and one disjoint
warmup per arm and draw. This is the identical declared public workload
in each paired draw, with independent key and encryption randomness.
Use a finite coordinated exclusive local reservation, GOMAXPROCS=2,
GOGC=100 and GOMEMLIMIT=4000MiB. The prepared driver lacks a bound
process observer so even a complete coordinated comparison is
diagnostic. Count full packet CPU including actual derived ciphertext
allocations, projection, residual/RMS, MLP and final residual. Record
stage totals, full alloc volume and serialized bytes. Charge prepared
plain coefficients and issuance separately. The existing latency
criterion remains a median paired ratio at most 0.95 with every key
block faster. It is a diagnostic decision criterion for this batch.

The key forecast for the candidate is 1,602,283,150 B, 22,020,816 B
below the unchanged composed bank. A verified reduction of this size
is a scoped storage result. Compare exact serialized receipts rather
than inferring process memory. End-to-end language model quality,
uniform precision, and joint security stay separate.
[B174 frozen first-block contract](174-paired-first-layer-spec.md) ·
[B176 paired mechanism evidence](176-dot-rounding.md)
