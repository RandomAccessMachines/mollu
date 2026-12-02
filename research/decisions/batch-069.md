# Batch 069 compact paired scheduling wins the single-query FFN cut

Rescaling once after each complete fold qualifies all five arms
on the frozen pretrained FFN. The compact repeated-slot schedule
cuts paired median complete latency by 18.09% and removes
97,000,440 bytes (41.85%) of serialized evaluation keys against
one-query diagonal E′. It wins all 20 paired observations and
all ten key-block medians. The identical 2,097,884 transmitted
bytes include a 1,835,422-byte request and 262,462-byte response.
The comparison starts with a client-owned normalized input and
includes the nonlinear gate and encrypted real release.
[Frozen protocol](../batches/069-fold-before-rescale.md) · [Qualification](../../benchmarks/batch-069-single-query-qualification.json) · [Timing](../../benchmarks/batch-069-single-query-m1max.json) · [Independent review](../reviews/batch-069-independent.md)

| Arm | Complete median | Projection median | Activation median | Key bank | Prepared coefficient bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Diagonal E′ | 216.020 ms | 124.721 ms | 36.643 ms | 231,756,414 B | 117,047,296 B |
| Repeated slots (two shards) | 334.832 ms | 167.547 ms | 73.446 ms | 135,280,254 B | 93,847,552 B |
| Coefficient trace (two shards) | 333.675 ms | 167.406 ms | 73.264 ms | 135,280,254 B | 93,847,552 B |
| Compact repeated slots | 177.002 ms | 84.067 ms | 36.688 ms | 134,755,974 B | 51,773,440 B |
| Compact coefficients | 175.854 ms | 84.223 ms | 36.694 ms | 134,755,974 B | 51,773,440 B |

The compact repeated-slot versus E′ paired ratio is 0.819104497
with range 0.805655–0.854332. The paired median difference is
−39.057 ms. Most of the difference lies at the first projection.
The compact layout projects into one nonlinear shard via
two plaintext products, one cap-six conjugation and five cap-six
folds, followed by a single rescale. The second branch's public
weights absorb its conjugation. Its upfront median key generation
is 238.546 ms versus 407.283 ms for E′. Counts and setup
stay separate from the complete span. The larger key caps relative
to the abandoned early-rescale schedule are included.
[Per-arm and paired replay](../../benchmarks/batch-069-single-query-replay.json)

Compact coefficients save approximately 1.08 ms in median
initial encoding relative to their matched slot control.
Their complete paired ratio is 0.994295485 and the online
medians are nearly equal. They tie on key, prepared coefficient,
request and response bytes. The 0.57% complete diagnostic
difference misses the 5% criterion, and there is no incremental
storage saving. Both two-shard schedules take longer than
E′. Retain the compact slot schedule as the stronger control.
The useful measured improvement comes from the compact paired
schedule under this input contract.

Every timed output met the backend gate across all 256 declared
complex slots. Across the five arms the maximum error relative
to each arm's clear encrypted polynomial is at most 2.70e-5.
The original-model aggregate error is approximately 0.669%,
with worst row about 2.92% in each arm. Qualification covered
both declared cohorts, including all 8,192 physical projection
slots. This is sampled precision. Batch 068's Lean bound rules out
the exact one-term 32-coordinate affine shortcut under its premises.
The two-term plaintext identity and tested representation are
separate from uniform CKKS accuracy.
[Exact rank and proof](batch-068.md)

The diagnostic run used one Go worker on Apple M1 Max.
It excludes setup from the complete request span, includes
encoding, encryption, native codecs, server operation and
decryption, and used measured disjoint warmups. The process
bracket saw system activity. There was no cooperative CPU
reservation. The aggregate process peak was 1,862,549,504
bytes across all arms, keys and buffers. That peak gives
no per-arm residency comparison. Neither network latency nor
joint related-key security was measured.
[Process bracket](../../benchmarks/batch-069-single-query-process.json)

The unresolved cost is getting the compact input from a
predecessor ciphertext. Direct client preparation is available
at this boundary. A reusable encrypted block must pay for
the layout conversion or absorb it into the previous encrypted
linear operation. Compare the complete path starting from
ordinary encrypted feature slots before transferring this win
to autoregressive inference.
[Next test](../continuation.md)

## Screen for standalone encrypted repacking

Start from the ordinary real slot vector with period 64 and
keep the measured compact evaluator's realized cap inventory.
The first 256 target slots must each depend nontrivially on
feature x₀. Thus the repacking map needs all 64 relative
rotation classes modulo 64. Consider linear combinations of
slot masks and rotations with at most two level-six rotations
per summand. The existing level-six rotation keys contribute
only class zero. Conjugation acts within slots. With t extra
nonzero classes, two rotations can access at most
`(t+1)(t+2)/2` classes by unordered sums including zero.
Even sharing classes between both stages needs at least ten.

Every currently provisioned nonzero rotation class has cap at
most one. At least 13,107,200 coefficient bytes are needed to
upgrade or add each class at cap six. The optimistic added
coefficient payload is at least 131,072,000 bytes. The measured
coefficient-payload margin over diagonal E′ is 96,993,280 bytes.
This rules out retaining the key saving with a separate
two-rotation full-cap linear repack and unchanged compact bank.
More compositional rotations, lower caps, a different layout
and fusion with an upstream map remain open.
[Recorded key caps](../../benchmarks/batch-069-single-query-m1max.json)

~~~sh
python3 - <<'PY'
import json
from pathlib import Path

raw = json.loads(Path("benchmarks/batch-069-single-query-m1max.json").read_text())
n = raw["ring_degree"]
plan = raw["plans"]["compact_slots"]
rotations = {str(pow(5, k, 2*n)): k for k in range(n//2)}
caps = {rotations[g] % 64: 0 for g in plan["galois_key_levels"] if g in rotations}
for g, level in plan["galois_key_levels"].items():
    if g in rotations:
        c = rotations[g] % 64
        caps[c] = max(level, caps[c])
assert caps[0] == 6 and max(v for k, v in caps.items() if k != 0) == 1
t = next(k for k in range(64) if (k+1)*(k+2)//2 >= 64)
upgrade_bytes = t * 16*n*(7*8 - 2*3)
margin = raw["plans"]["diagonal"]["modeled_key_coefficient_bytes"] - plan["modeled_key_coefficient_bytes"]
assert (t, upgrade_bytes, margin) == (10, 131072000, 96993280)
assert upgrade_bytes > margin
PY
~~~

## Reproduction

Build the same binary and set the fixture and identity variables
as in the Batch 067 reproduction, now with an empty B069 output
directory and the order below. The archived timing has a separate
execution UUID and its process bracket binds its child PID and
binary, source and finished artifact hashes.
[Build and fixture setup](../batches/067-single-query-trace-ffn.md#reproduction)

~~~sh
out="$PWD/.check/b069/local-$(uuidgen)"
mkdir -p "$out"
export MOLLU_SINGLE_QUERY_FOLD_ORDER=fold-then-rescale
export MOLLU_SINGLE_QUERY_MODE=qualification
export MOLLU_B067_EXECUTION_ID="$(uuidgen)"
export MOLLU_SINGLE_QUERY_RECEIPT="$out/qualification.json"
GOMAXPROCS=1 GOGC=100 .check/b067/quantized.test \
  -test.v -test.run '^TestBatch067StoriesSingleQuery$'
export MOLLU_B067_QUALIFICATION_SHA256="$(shasum -a 256 \
  "$out/qualification.json" | cut -d' ' -f1)"
export MOLLU_SINGLE_QUERY_MODE=timing
export MOLLU_B067_EXECUTION_ID="$(uuidgen)"
export MOLLU_SINGLE_QUERY_RECEIPT="$out/timing.json"
GOMAXPROCS=1 GOGC=100 .check/b067/quantized.test \
  -test.v -test.run '^TestBatch067StoriesSingleQuery$'
python3 -m experiments.stories_ffn_single_query_replay --check-current-sources \
  | diff - benchmarks/batch-069-single-query-replay.json
~~~
