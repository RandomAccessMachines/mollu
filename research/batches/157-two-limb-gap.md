# Batch 157 · Does the smaller field eliminate a ciphertext limb?

Frozen 2026-12-03 KST at `535b7c973c7020fa756d3f4fee2dd8b52d602993`
after the B156 matched-Q diagnostic and before this run. B156's Q2
to Q1 split takes one more rotation and loses to the exact wide
control. Its narrower plaintext carrier matters to the gap producer
only if it changes a physical deployment cost.

Try the same frozen N=16384 packet, one relinearized product and
one rescale, from Q1 to Q0. Allocate only the first two B156 Q
limbs and the same P. Compare the exact F40 wide field, the selected
F26 centered split, and simpler separately quantized F14/F14 dot
inputs. For F14 use the first centered split prime 9,841,868,801
from B155. Generate its digits directly from the public projected
model and reuse the unchanged B132 fixture and F30 tail. B155 and
B156 establish this tail only in exact finite arithmetic. The new
native check ends at the gap. Decode every slot, check exact
signed representation, and require Q0, degree one, BGV scale one.

Use three key draws and the cyclic order `wide, split, F14`,
`split, F14, wide`, `F14, wide, split`. This balances each process
position. Reuse compatible key material per draw. Warm up each arm
on the disjoint pair. Report per-arm accuracy, the first failed
stage, and CPU and serialized active key/input/output bytes for
successful arms. Failures of the diagnostic control are research
outcomes. Source drift, an invalid reference or execution failure
invalidates the measurement. These are single-process diagnostics.

Prefer the exact wide producer if it passes. Otherwise choose
the qualifying lower-cost approximate producer for this isolated
output. If the simpler F14 control passes at the same physical
geometry, no extra rotation or extracted high digit is justified
on cost. Closing the Q0 gap comparison does not qualify B153's
remaining Q1/Q2 continuation. Do not add a bootstrap, change an
output criterion, or retry keys to change a failed outcome.

## Outcome

| Q1 → Q0 producer | Median CPU | Request | Reply | Active serialized bank |
| --- | ---: | ---: | ---: | ---: |
| Exact wide F40 | 7.136 ms | 1,573,866 B | 262,462 B | 3,146,302 B |
| Direct F14/F14 | 7.581 ms | 1,573,866 B | 262,462 B | 3,146,302 B |
| Centered split F26 | 8.810 ms | 1,573,866 B | 262,462 B | 3,670,710 B |

All three arms pass all warmups and occupied packets, covering
every physical slot. Exact wide wins every paired CPU comparison
against each alternative. Split/exact has median paired ratio
1.232865. The exact producer can remove the same limb and retain
the wider integer without an extra rotation. Retire the split
as an isolated gap optimization. If a later encrypted gain
return actually benefits from a smaller plaintext field, charge
that end-to-end property as a separate comparison.
[Raw](../../benchmarks/batch-157-two-limb-gap-raw.json) ·
[Replay](../../benchmarks/batches-154-157-projection-ingress-replay.json)
