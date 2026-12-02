# Resume Mollu after Batch 016

The frozen comparison is closed below both targets. The same-return
full-ring deployments pass sampled correctness. Mixed Trace loads
3868 MiB instead of the native 3988 MiB, with lower observed peak
RSS in both recorded runs. The timing gate excluded both follow-up
windows and the three-start budget is spent. The 128-schedule oracle
rules out a 10% payload improvement at these full prefixes.
[Decisions](decisions/batch-016.md) · [Independent review](reviews/batch-016-independent.md)

## Next bounded mechanism

Test consumer-specific Q-prefix capping on the same two-cycle native
and mixed deployments. First derive each native key's largest Q
prefix across its actual consumers while keeping its P basis. Start
with a suffix-only key at a lower level. Compare a full key and its
capped compatible row and limb restriction on real same-key inputs
at each consumer level. Validate the shape and representation of the
capped rows. Keep native 15873 full where it serves Trace. Compute the
new resident unions for both baselines before reserving a timing
window. Apply the same cap policy to both, preserve both output
checks, and report bytes, heap, peak RSS and time independently.

## Reproduce the completed experiments

Replay the archived evidence without consuming a reserved window.

~~~sh
bundle=benchmarks/batch-016-frozen-confirmation
python3 experiments/replay_batch015_review.py \
  --campaign "$bundle/campaign.json" --window "$bundle/observer.json"

bundle=benchmarks/batch-016-mixed-one-p-retry-interference
python3 experiments/replay_batch015_review.py \
  --campaign "$bundle/campaign.json" --ineligible-window "$bundle/observer.json"

python3 -m experiments.trace_schedule_oracle \
  | diff - benchmarks/batch-016-trace-schedule-oracle.json
~~~

To build the exact measured revisions, use fresh detached worktrees.
Build before any measurement reservation. The current Python launcher
records the archived source identity and uses the prepared binary
under the supplied cooperative reservation.

~~~sh
mkdir -p .check/reproduce-b016
git worktree add --detach .check/reproduce-b016/frozen-src 94d72b35d15287a43c151d643ab220252ca21797
git worktree add --detach .check/reproduce-b016/mixed-src 45b0be77fb1dc6160709369547cb9c79296d18ba
python3 - <<'PYTHON'
from pathlib import Path
from experiments.observe_cpu_window import prepare
base = Path(".check/reproduce-b016").resolve()
for mode in ("frozen", "mixed"):
    prepare(base / (mode + "-prepared"), base / (mode + "-src"))
PYTHON

# In a future coordinated reservation, select the matching prepared binary and mode.
python3 experiments/observe_cpu_window.py run \
  --prepared .check/reproduce-b016/frozen-prepared/prepared.json \
  --reservation /path/to/current-confirmed-reservation.json \
  --attempt .check/reproduce-b016/frozen-executions --mode confirmation
~~~

For the same-return mixed experiment use `mixed-prepared`, a separate
attempt series and `--mode mixed-one-p`. Preserve the UUID bundle
and its ineligibility reason if the sampled window fails.
[Provenance schema](batches/016-provenance.md) · [Frozen protocols](batches/016-cpu-protocol.md)

## Boundaries to close

| Dimension | Remaining obligation |
| --- | --- |
| Precision | Certify complex domains and mode bounds with separate encoding, switch, rescale, EvalMod and prior error. Sampled selections stay outside the certified catalog. |
| Security | Estimate the exact ordinary dense fixed-weight and sparse exposures, then analyze the actual joint related-key graph including the bridge cycle and all published P-bases. |
| Runtime and memory | Use the eligible frozen control and the recorded mixed deployments when testing consumer-derived Q caps. Mixed timing remains diagnostic. A pinned KLSS smoke test passed at its own parameters. |
| Implementation correspondence | Prove the mapping from runtime residue arrays, selected CRT groups, bit representations and rounding to Lean. Existing phase and quotient-coefficient witnesses and Go equality tests supply narrower evidence. |
| Workload | Keep encrypted projections and contractions separate from full attention and token selection. Add a matched rectangular CKKS/GL comparison with conversion and cache continuation. TFHEpp has an open, pinned CPU path for a small GL starting point. |
| Cross-basis planning | Preserve key identities, active Q/P, declared error state, cached decomposition provenance and live buffers before intermediate dominance pruning. Compare calibrated costs against held-out runs. |
