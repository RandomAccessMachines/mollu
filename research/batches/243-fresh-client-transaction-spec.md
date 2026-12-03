# Batch 243 · First classifier request from a fresh client

Frozen on 2026-12-04 KST before the timing campaign. Test whether
the B241 winner keeps a speed and wire advantage when every timed
request includes fresh client setup. Use the trained two-stage
classifier, 512 queries and ten released scores per query. The
profiles are the B242 prepared implementations of B241's standard
CKKS arm B and early-drop packed BGV arm C. Keep the original Q,
empty P and evaluation-key banks, tight codec, packed layouts,
exact rounded outputs and B241 numerical gates. The standard
threshold is 0.25 on hidden and final errors including the existing
paired complex metric. BGV remains exact.

Build one public parameter, weight and frame plan and one evaluator
workspace for each scheme outside the clock. Record the cost and
digest of that preparation and check that its immutable data survives
the run. Both profiles share the same policy of placing compatible
public plans at both ends. The server serially reuses its ciphertext
workspace. Each invocation creates a new native symmetric key,
encryptor, decryptor, and both private codec bindings, including
construction and first use of their internal buffers. No client
reuses a key or plaintext scratch. Check the distinct key material
locally after the timed spans and retain only the outcome of the check.

Measure wall time from immediately before fresh client creation to
delivery of all rounded scores. Include client setup, encryption,
tight request encode and decode, both encrypted layers, packing the
reply and reconstructing and releasing the scores. The only returned
frame is the two-ciphertext reply. Hidden ciphertexts are held for an
out-of-band test check. Trusted validation, material and frame hashes,
and the B242 diagnostic repeat and extra frame restores stay outside
the measured boundary. Record process CPU, allocations and garbage
collections and separate each timed stage. The comparison covers a
first request on a warm prepared evaluator in one process. Network,
new process startup, distribution of public plans, and peak resident
memory remain separate costs.

Use twelve blocks, alternating BC and CB six times. Each arm in each
block runs an extrema warmup and the two original B047 confirmation
cohorts in order. All three requests sample distinct native client
keys, including the untimed warmups. Keep all 24 warmups and 48 timed
observations. The statistical unit is one paired block. Compare the
sum of the two first-request latencies in each block, with descriptive
first-arm strata. Require an eligible observer-bound exclusive CPU
window, exact frame sizes of 7,243,840 B for B and 6,809,664 B for C,
and every validation gate. Use GOMAXPROCS=1, GOGC=100, and
GOMEMLIMIT=2200MiB. A joint win needs a median C/B wall ratio at most
0.95, a wall ratio below one in every block, and lower measured wire.
Stop at the first eligible campaign or a completed numerical failure.
Allow at most three starts for infrastructure or isolation failure.

The result concerns the first invocation of this trained model on
preloaded public plans. Security differences between the actual
chains are still in scope for separate analysis. [B241 full-transaction
baseline](241-early-bgv-transaction.md) · [B242 native ownership
preflight](242-fresh-client-plan.md)
