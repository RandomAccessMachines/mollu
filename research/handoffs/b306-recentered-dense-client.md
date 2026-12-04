# B306 handoff · Recentered dense classifier

State **evidence**. The first eligible campaign passed the frozen
comparison. [Measured result](../batches/306-recentered-dense-client.md)

Discovery supplied the B305 CI scale and new centers. B306 Optimization
froze the comparison at
`0b6df06d55e567ef4945b5af8213b22a86c6aa84` from
`d76f929a43202db9224411759f14033b835c633f`.
The Research Director owns the cooperative Prune hold, exclusive CPU
reservation, launch, and independent campaign review. The runner shares
B304's encrypted transaction and accuracy and timing checks. B304's
numerical refusal remains closed.
[Frozen contract](../batches/306-recentered-dense-client-spec.md) ·
[B304 disposition](../batches/304-dense-fresh-client.md)

B305 recentered m166 passed four fresh draws across its two qualification
fixtures. The maximum final complex error was 0.09222025633152953.
The new observer mode checks the archived native and independent review
digests before building and again before launching. The review also
exhibits an ideal overflow for a separate repeated-row packet, so the
B306 claim is confined to the fixed B301 timed corpus and the B303
warmup. The latter is independently gated during the run.
[Native qualification](../../benchmarks/batch-305-ci-recenter-raw.json) ·
[Independent review](../reviews/batch-305-independent.md)

Prepare from a clean revision containing the frozen B306 spec and B305
dependencies. The public-plan regression instantiates both native codec
descriptors, checks the qualified recentered frame and actual scales,
and checks both wire lengths. It creates no private keys.

```sh
prepared="$PWD/.check/b306-prepared/bound-v1"
python3.12 -B tools/research_resources.py run --owner mollu-b306-prepare --kind build \
  --cpu 2 --ram-mib 3800 --scratch-mib 320 --wait-seconds 25 -- \
  python3.12 -B -m experiments.observe_cpu_window prepare \
    --output "$prepared" --mode classifier-recentered-dense-client
```

Once an exclusive window is coordinated, the Research Director binds
the exact hold and launches the new series. The reservation covers
Prune and Mollu heavy work. Use fresh local values for
`B306_COORDINATION_EVIDENCE` and `B306_COORDINATION_END_WALL_NS`.
The first eligible or numerically refused execution closes the series.

```sh
reservation="$PWD/.check/b306-campaign/reservation.json"
series="$PWD/.check/b306-campaign/series"
python3.12 -B tools/research_resources.py run --owner mollu-b306 --kind measurement \
  --cpu 1 --ram-mib 2600 --scratch-mib 128 --wait-seconds 20 --exclusive \
  --observer-reservation "$reservation" --window-seconds 60 \
  --coordination-evidence "$B306_COORDINATION_EVIDENCE" \
  --coordination-end-wall-ns "$B306_COORDINATION_END_WALL_NS" -- \
  python3.12 -B -m experiments.observe_cpu_window run \
    --prepared "$prepared/prepared.json" --reservation "$reservation" \
    --attempt "$series" --mode classifier-recentered-dense-client
```

Feed the resulting UUID bundle to
`python3.12 -B -m experiments.replay_b304_dense_fresh_client`.
The replay labels incomplete, ineligible and eligible runs and
suppresses comparative statistics after a numerical refusal. Practical
success requires smaller actual packets, a paired median speedup of
at least 5%, and improvement in all twelve blocks. Matched security,
uniform precision and physical network time remain open.
