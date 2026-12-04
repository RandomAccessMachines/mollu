# Batch 301 · Fully occupied same-client BGV classifier

Frozen on 2026-12-04 KST from 52ad30d before the exact
experiment. This batch tests throughput for one requester
with eight 512-query cohorts available at the same boundary.
Use one client and one preloaded common model plan in
every candidate and control. Do not combine unrelated keys.

Keep the B243/B256 BGV Q=(1125899906826241,33538049,33292289),
empty P, T=147457, dimension 4096, all 64 protected input
columns, all 10 hidden columns and all 10 exact released
scores. Use the original first layer and joint score basis,
with original affine centers and no learned client map.
The B243 input is repeated in a degree-512 subring. Replace
it by dense T-slot encoding, preserving the ordinary early
and final BGV drops and degree-four reply. The direct dense
release has ten frames, with no rotation or relinearization
keys. Check the full client encode through score release in
an exact zero-mask phase model, with an independent
slot-domain integer oracle and a direct negacyclic test.

Use all 1,536 archived B047 queries once, with the
confirmation rows first, then the pilot. Fill the remaining
slots deterministically with public quantized features
generated as the first sixteen bytes of SHA-256 of
`b"mollu/b301/stress/v1"` followed by the eight-byte
little-endian slot index, four two-bit features per byte.
Retain score and centered phase failures separately for
archived and synthetic lanes. At every drop check
representative headroom and the exact BGV quotient in
physical phase coordinates. A zero-mask failure on the
archived cohort refutes this exact profile. A synthetic
failure can instead expose the original centered model
domain. No native error or uniform bound follows from a
zero-mask pass.

Use the original 32-byte packet header, exact limb widths,
and returned polynomial component counts. Price sequential
B243/B256 transactions with repeated setup removed for the
same client and public plan, plus fully occupied CKKS
controls at the archived standard and CI geometries.
Charge two fully real standard CKKS requests or one
full-capacity CI request. Include the optimistic byte floor
for a standard complex-lane control that can share the
quadratic. These dense controls need new runtime and
accuracy evidence. Report bytes, separate request/reply
work counts and unmatched precision or security scopes.
An exact full-rank check on the public centered score
matrix tests whether fewer class planes could suffice with
a common fixed linear class decoder on this cohort.

The underlying batching is established CRT SIMD.
Only advance the specific complete classifier geometry if
the changed phase and byte model survive. No changes to
public-plan startup policy, native benchmark, key issuance,
private Transformer claim or scheme novelty claim.
[Smart–Vercauteren SIMD](https://eprint.iacr.org/2011/133) ·
[BGV](https://eprint.iacr.org/2011/277) ·
[Kim–Song real slots](https://eprint.iacr.org/2018/952) ·
[DuetFHE §III-A](https://arxiv.org/html/2611.29350v2#S3.SS1)
