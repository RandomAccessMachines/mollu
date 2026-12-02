# Batch 016 execution provenance

The Batch 015 observer accepted an unrelated ten-minute window from
2020 with one declared check as a companion to a current campaign.
The duration constraint measured a property of the submitted
record without linking it to the process that evaluated the ciphertexts.
That legacy schema remains available through diagnostic replay.

## Recorded launch

Build the exact test binary before the shared reservation. Keep the
source tree at the prepared revision and fingerprint, including dirty
tracked and unignored files if present. The build receipt records
`go test -c -p=2`, its working directory and Go version, and the
binary SHA-256. The test invocation then uses the direct prepared binary
with the original campaign test selection, repetition, timeout, and
verbosity. The runtime environment is allow-listed, with GOMAXPROCS=2,
GOMEMLIMIT=6800MiB, GOGC=100, the campaign mode and layout, and the
local subprocess context. The wrapper does not copy the caller's
other environment into the experiment.

A launch creates an independent UUID subdirectory of the named
attempt series and atomically refreshes `latest.json`. The new attempt
starts out ineligible. Its `expected.json` binds the run to the frozen
protocol and configuration digest, source and binary identities,
full test command and allowed environment, host and clock origin
specification, and the coordinator's reservation. The wrapper writes
this manifest before Popen, passes its filename and the UUID, and
checks the exact process it launches. The test records the manifest and
actual executable hashes, its PID and parent PID, and timestamps
before campaign preparation and before writing the report. The
two-cycle samples carry the same UUID and bracket timestamps taken
at the current timer boundaries. Hashing and writing take place outside
the online spans.

The wrapper retains a process log and records the PID, parent PID,
launch interval, observed exit and return code. The observer polls
`ps -axo pid=,ppid=,pcpu=,comm=` before launch, during execution and
after the wait. All snapshots include success, counts, endpoints, the
observed campaign process when live, and relevant competing processes.
It samples approximately every two seconds during execution. A process
outside the campaign ancestry is counted if its program name ends in
`.test`, it is a known build or verification executable at 25% CPU
or above, it is Python or Sage at 45% or above, or it reports at least
85% CPU under any name. The built-in Go worker processes are descendants
of the observed campaign. The observer's own process is excluded.
The process image name reported by ps supplements the PID and parent
witness. Executable identity is checked by hash.

The observer timestamps a snapshot immediately before invoking ps and
after parsing its output. The upper bound on the gap between adjacent
observations includes the full interval from the earlier snapshot start
through the later snapshot end. It is limited to five seconds. The
observer must see the held Popen identity at least once during the
execution. Its clock timestamps are compared only within this observer
invocation and its recorded host and boot identity. Monotonic values
from different processes are never compared to Go monotonic values.
Wall intervals must remain consistent with the observer's elapsed
intervals within a 100 ms tolerance. Go's sample wall endpoints must
lie in the actual Popen interval and have durations consistent with
the corresponding online measurement. A clock discontinuity outside
this allowance disqualifies timing.

A completed record hashes the exact campaign bytes, process output,
expected launch manifest, observed snapshots and the binary after
exit. Replay verifies these bindings, the actual launch PIDs, mode and
configuration, process-observation coverage, normal exit, every timed
sample, and the coordinator's reservation. The execution evidence
defends against stale or accidentally mismatched files under the
trusted local wrapper, runner, and coordinator. It does not attest a
coordinated rewrite of the entire bundle by someone who controls all
files and processes.

## Reservation and outcomes

A successful reservation is a cooperative agreement covering Prune
and Mollu benchmarks, builds, calibration, estimation and verification.
Preserve the actual scheduler or Herdr agreement as the evidence
for the local receipt. A process check supplements that agreement
and can miss work between snapshots. A low-load snapshot does not
create a reservation.

The reservation receipt has schema `mollu-cpu-reservation/v1` and
contains `reservation_id`, `coordinator`, `host`, `start_wall_ns`,
`end_wall_ns`, `covered_work` and `evidence`. The host is the output of
`hostname`, the times are Unix nanoseconds, and `covered_work` includes
`mollu`, `prune`, `builds`, `calibration`, `estimation` and
`verification`. The referenced reservation must cover the actual
preflight and execution interval. The observer creates a new attempt
even if the receipt is absent or the preflight fails. An expired
reservation stops the wrapper's own process group. Other jobs remain
under their existing scheduler.

The observer reports execution completeness, numerical and metadata
correctness, provenance validation, reservation, observed
interference and timing eligibility. Latency and memory targets are
separate and replay computes them only for an eligible timing run.
The series allows at most three launched attempts for a protocol.
A complete eligible execution or observed numerical failure closes
its series. Incomplete, aborted and interfered attempts retain their
raw evidence and classification. Use the same series path for retries.

~~~sh
python3 experiments/observe_cpu_window.py prepare --output .check/b016-prepared
python3 experiments/observe_cpu_window.py run \
  --prepared .check/b016-prepared/prepared.json \
  --reservation /path/to/acknowledged-cpu-reservation.json \
  --attempt .check/b016-confirmation \
  --mode confirmation
# Use the UUID directory printed by that execution or the fresh pointer in latest.json.
python3 experiments/replay_batch015_review.py \
  --campaign .check/b016-confirmation/UUID/campaign.json \
  --window .check/b016-confirmation/UUID/observer.json
python3 -m unittest experiments.test_execution_provenance
~~~

Archive each attempt subdirectory together. The eligible bundle
contains `expected.json`, `observer.json`, `process.log` and
`campaign.json`. A failed preflight has an observer record and may have
no launch manifest or campaign file. A process can be hard-killed
before its final evidence update. The fresh initial record stays
ineligible in that case. Earlier attempts remain addressable by
their own UUIDs.

The focused regressions cover the reported stale window, wrong run
and process identities, executable, configuration and result hashes,
missing or malformed process evidence, sampling gaps, observed
interference and reservation coverage. They exercise stale-file
replacement after preflight failure, distinguish a captured numerical
failure from an observer failure, and launch a real short synthetic
process to bind its observations and result. The synthetic test uses
fixture coordinator and performance records.

[Observer](../../experiments/observe_cpu_window.py) ·
[Independent provenance validation](../../experiments/execution_provenance.py) ·
[Regression coverage](../../experiments/test_execution_provenance.py) ·
[Frozen Batch 015 contract](015-full-pipeline.md)
