# Batch 171 · Shared-power projection through the same RMSNorm

Frozen 2026-12-03 KST before full-ring evaluation. B168's
polynomial, exact split, integer lift, and 16-product schedule
stay fixed. Use the same physical output at Q6 as the tuned
B170 composed ordinary CKKS control, then apply the identical
encrypted skip, Hermitian energy, P15 inverse root, and trained
gamma suffix. Preserve all B170 intermediate contracts and
the original `5e-4` projection, `5e-4` fitted RMS complex,
`2e-3` model RMS component, and `5e-4` guard magnitude gates.
The complete output is level 0 and scale `2^34` with 2,048
declared scalar features on each packet.

Use N=16,384, the exact tuned B170 Q/P (shared arm removes
only Q14 at parameter construction), 8,192 physical slots,
and the unchanged B132/B154 request fixture. Give both arms
the same realized secret, the exact same encrypted skip, and
the exact same Q6 terminal and Q5 additional energy keys
inside each block. The high-prefix evaluation keys are issued
at each arm's true cap. Separately encrypt the same Q/K/value
words at each arm's levels and prescribed scales. Each
recorded bank carries only the selected arm's required material.
Use fresh key draws and retain the two profiles' real exposure.

Run one correctness pilot on both arms. On success, run four
fresh diagnostic key blocks in composed, shared; shared,
composed; composed, shared; shared, composed order. Each arm
executes one disjoint public-fixture warmup and
one measured packet of 32 independent two-token pairs. Keep
`GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB`, use an exclusive
local reservation for the paired campaign, and record Prune's
coordination. The driver is diagnostic without the current
bound observer. Timers cover one complete projection, residual
and RMS chain, with operation tracing and checkpoint retention
in both arms. Exclude public coefficient preparation, hashing,
key/input issuance, and trusted decryption from the online
span. Key generation, request bytes and allocation volume are
separate fields. Report paired whole-CPU ratios and absolute
differences. A diagnostic practical win requires improvement
in every key block and median ratio at most 0.95.

The preregistered serialized key geometry is 308,829,518 B
composed and 278,943,086 B shared. The requests are predicted
as 17,828,692 B and 17,566,532 B. Both predict a 262,462 B reply.
The lower cap on the three dot rotations still covers their
Q5 use in the suffix. The actual resident set and concrete
security are different obligations from these byte counts.
Keep any first failure and diagnose only its causal stage
before a separately declared experiment.

[Frozen projection](168-shared-weighted-spec.md) ·
[Paid encrypted successor](170-projected-residual-rms.md)
