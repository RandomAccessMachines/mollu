# Batch 016 CPU protocol

Frozen on 2026-12-02 before full-ring collection. Mollu starts at
`8a9990c65c358e5c390dba471888031e84dbf271`. Prune starts at
`bb1a708` as a read-only source and shared host participant.

## Frozen confirmation first

The Batch 015 frozen workload and output contract govern the
confirmation. Keep the native one-P aggregate and stock Trace, versus
the two-P aggregate and exact indexed 14-row Trace. Keep the full
Q chain, 128 complex slots, two chained cycles, 8 paired timed inputs
under 4 independent keys, input fixture IDs, warmup, and AB/BA block
order. Preserve GOMAXPROCS=2, GOMEMLIMIT=6800MiB, and the effective
default GOGC=100. Compile the provenance-instrumented runner before the
reserved window. Execute its test binary directly with the same Go
test selection and timeout. The numerical paths and the span from
the start of the two-cycle copy to the completion of the second
projection are unchanged. The runner hashes the expected manifest
and binary before compiling public plans. It emits sample wall-clock
endpoints outside the online and allocation spans.
[Original contract](015-full-pipeline.md) · [Repaired runner](../../experiments/ckks/minimal_pipeline_execution_test.go)

Obtain a cooperative Herdr reservation for all Mollu and Prune
benchmarks, builds, test suites, calibration, Sage and security
estimation, Lean and standalone verification. Keep review-agent jobs
idle during measurement. Accept an observer only for the actual
launched prepared binary and matching execution receipt. Report
execution completeness, numerical gate, binding, reservation,
observed interference, timing eligibility and both target decisions
individually. The sampled process observer supplements the reservation.

Wait at most seven minutes for a usable reservation once the checked
binary is ready. Allow up to three started confirmation attempts.
Retain each attempt and its disposition. Replace only a failure of
execution infrastructure, evidence binding or isolation, and only
when a fresh reservation remains available. A reported numerical
failure closes the sampled question and requires diagnosis even if
the test command exits nonzero. A valid run closes the timing question
regardless of observed speed. The historical runs remain diagnostic.
Apply the original 5% paired median target with improvement at every
key block, and the original 10% key-payload target with lower heap and
RSS medians.

## Same-return and mixed follow-up

Start after the frozen confirmation has a decision. If timing access is
blocked, limit work to lightweight exact and sampled correctness tests.
Use separate deployments under fresh keys for the eligible follow-up.

| Arm | Return | Trace |
| --- | --- | --- |
| A | Shared realized P0 aggregate | All native |
| B | Same aggregate | All grouped |
| C | Same aggregate | Native first step using resident key 15873, then six grouped steps |

Use `mixed-one-p`, four independent draws and two timed inputs per
draw, disjoint two-cycle warmup, and fixture IDs `1800+10*draw+index`.
Use block orders ABC, CBA, BCA and ACB. Each pair has two blocks in each
relative order. Position counts are (2,0,2) for A and (1,2,1) for B
and C. Keep the existing two-cycle input and output contracts, native
scale and level handoff, preparation and allocation boundaries, and
the same active prefixes. Compare A/B, B/C and A/C separately. Use
ratios and paired differences by key and relative order. For the
candidate apply the same latency and memory targets against A.
Record a smaller scoped change if supported, with the target status
unchanged.

Within each draw compare the actual SHA-256 receipts and availability
of compatible material. C extends the suffix's native key 15873
consumer list at Q level 16 and P level 0. The exact grouped material
for the same Galois element belongs only to B. The one-row return and
common suffix and low bridge materials must be realized-identical
where shared. Use trusted phase diagnostics for one input at both
cycles outside all comparison worker timers.

If full-ring B rejects the one-P return, diagnose the earliest
violated contract. After a narrowly justified correction or a
rejected one-P hypothesis, a separate `mixed-two-p` experiment uses
fixture IDs `1900+10*draw+index`. Share the realized two-P return for
B and C. A remains native with its one-P return. Keep all gates and
the four-block design. A compute block leaves the full-ring
follow-up unexecuted. Small measurements remain correctness evidence.
