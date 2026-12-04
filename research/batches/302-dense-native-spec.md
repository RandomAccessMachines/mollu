# Batch 302 · Native dense BGV and CI classifier correctness

Frozen on 2026-12-04 KST from fc36fa1 before native code.
Execute the 4,096 B301 query rows per arm from original
encrypted quantized columns to all ten released scores.
The first 1,024 rows are the held-out confirmation cohort,
the next 512 are the archived pilot, and the final 2,560
are fixed synthetic rows. Bind the actual full-domain
feature digest to B301. Keep one common public plan per arm
and use fresh private keys with each draw. Encrypt all 64
input columns. No client-side weights or nonlinear work.

Start with dense early BGV, N = 4096, the unchanged B243
Q=(1125899906826241,33538049,33292289), T=147457, empty P.
Use the original full ambient plaintext codec and order,
actual first and final drops, Q1 hidden degree two and Q0
score degree four. Reopen actual tight request and reply
bytes, with exact word and metadata equality and no
backing aliases. Send ten dense reply columns. The exact
quotient audit must check every active component and
physical T-scaled phase coefficient at both BGV drops.
A measured wrap, nonfinite value, wrong original score or
nonzero exact hidden error rejects the observed profile.
Report the observed native headroom independently of the
B301 transparent model.

Compare under the same occupancy with dense CI-CKKS at
the existing B238 N=4096, empty P, exact Q chain and
scale 83·2^22. Disable the sparse encoder and packed reply
while preserving the original two nonlinear layers, both
drops, original individual score centers and degree-four
shape. Require finite absolute complex error at most 0.25
on every hidden coordinate and released score and zero
rounding failures. Report hidden and final errors for the
three input groups separately. Preserve the first failed
endpoint if either mode fails. Dense CI supplies the
same one-slot-per-query capacity and zero-key comparison.
No dual-lane approximation variant is authorized here.

Run two fresh correctness draws per mode, serially. Use
a one-CPU cooperative verification lease with GOMAXPROCS=1,
GOGC=100 and GOMEMLIMIT=2200MiB. Preserve failures and
do not tune the basis. This is no timing measurement,
live-residency result, uniform precision, matched
security or private Transformer workload claim.
[B301 exact input and cost model](301-full-occupancy-bgv.md) ·
[B238 CI scope](238-ci-quarter-reply.md) ·
[B243 preloaded sparse control](243-fresh-client-transaction.md)
