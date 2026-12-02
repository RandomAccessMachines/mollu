# Batch 046 run the two trained nonlinear stages under encryption

Freeze 2026-12-03 KST before encrypted profile screening.
Use the [frozen trained graph](046-learned-two-stage.md). Plain
input work is the public four-symbol quantizer and the invertible
anchor-and-differences transform. Both squares, both weight maps
and both reductions run on the server. Release the ten original
integer logits at the client after restoring the public centers.
Verify the ten hidden coordinates before judging the second stage.

Partition 64 anchored features into `m` equal sets with
`m` in `{1,2,4}`. Within a query row, slot `(f*16+h)*width+j`
stores feature `f`, hidden coordinate `h` and query `j`. Each
input feature is repeated along the hidden axis. Square each
input ciphertext. Apply the two public weight masks to its
linear and quadratic branches and sum the results across
feature sets at degree two. Relinearize once at the merged
output. Optional public rescaling precedes the first reductions.
Sum over the feature slots with `log2(64/m)` rotations, then
add the hidden bias and subtract its fixed center. Each feature
slot at a given hidden index now holds the same hidden score.

Use redundant first-stage feature positions to hold the ten
output classes. At feature position `f` put the second-stage
linear and quadratic weights for class `f % 16`. Zero-extend
both hidden and output dimensions to 16. Apply the square and
the weighted sum, relinearize and optionally rescale. Four
doubling rotations sum the consecutive hidden coordinates.
Read only positions with hidden index zero. The direct slot
layout applies to both BGV and CI-CKKS. The real CI control
uses one cyclic row. BGV uses two independent rows and splits
the query batch across them, duplicating the query at width one.

Screen each profile at one feature set and query width one on
the first 24 stored test cases and all 20 exact hidden extrema.
The BGV gate requires exact hidden coordinates and final scores.
CKKS requires absolute coordinate error at most 0.25 on both
layers, comparison to the ideal integers and correct rounded
release. Keep all failures, including the first failed stage.
Order independently passing profiles by degree, active ciphertext
limbs and exact total QP. Label profiles above the tracked
ordinary-LWE category limit diagnostic. Check realized primes and
the actual key bases. Cite the category limit as screening evidence.
Replay the strongest relevant passing real CKKS comparator with
its smallest adequate basis; its public masks and rescale choices
need not match BGV's exact encoding choices.

The paired small-width comparison uses width one and eight,
all feasible feature-set sizes, four independent key blocks in
ABBA order and one hidden-extrema warmup for each arm. Width one
uses cases 24–31. Width eight uses four consecutive blocks
covering cases 32–63. Record layout, encode, input encryption,
first stage, second stage, decrypt, selected decode and rounding,
transport bytes, provisioned banks, timing boundaries and setup.
Timing-loop errors disqualify an arm at that geometry. Serial
host latency is diagnostic without an eligible reservation.

The first BGV screen retains the complete product through both
squares. When its two-prime profiles pass the hidden gate and
fail the final gate, test a separate scale schedule. Use a
rounded BGV modulus drop after the merged first relinearization
and optionally after the second. Charge the rotated bases at
their actual levels and check the resulting scale modulo T.
For scale-invariant tensoring use the standard backend rescaler
explicitly, since the scale-invariant evaluator's rescale API
leaves the ciphertext unchanged. Freeze this comparison before
collecting any timing results. Keep the original screen receipt.

The linked joint-output certificate supplies a separate exact
modulus intervention. It preserves the first layer, replaces the
last terminal coordinate by the raw sum of the ten outputs and
reduces the usable batching modulus to 147,457. Restore the
original score by subtracting the nine other released scores.
Use the same original output contract and the archive's verified
terminal centers. Screen this version alongside the original
basis, including a two-prime 60+60 arm with a final drop. Effects
on each layer's noise and actual ciphertext width determine
whether this model reaches a useful cost reduction.

The two-prime joint paths failed. The smaller plaintext modulus
still supports all 8,192 slots at degree 8,192, whereas 188,417
supports only 4,096. The width-eight survivor test therefore
tries the exact joint basis on the already screened three-prime
ordinary BGV schedule and measures it against passing real CI
with split first-rotation digits. Also keep the ordinary CI
headroom profile as a lower-bank control when its extrema gate
passes. This is a separate follow-up to the equal-basis timing.
Also test a CI control that splits only the earliest two feature
rotation switches. Subsequent feature reductions amplify their
errors, so this may retain the smaller ordinary bank everywhere
else. The split count and gate are fixed before measuring it.

If the joint width-eight candidate passes and the fully split CI
control is the surviving comparator, carry out one further matched
modulus check. The joint BGV arm uses exactly the Q and P requests
of CI-CKKS 206 and retains the same two drops. Keep the original
standalone CI, split CI and joint-BGV observations. The common
moduli control changes neither the real/base-ring distinction nor
the suites' required key-dependent-message assumptions.

An exploratory CI probe already inspected some of the first 64
test inputs. Before inspecting another cohort, fix the two passing
width-eight one-input settings, joint BGV-211 and split CI-206.
Repeat the paired ABBA test only at that geometry on archived test
indices 64–95, with fresh independent keys and the same extrema
warmups. Report both runs. This control changes no weights,
parameters, kernels, layout, output gate or cost criterion.

This compares trained two-stage inference and separates sampled
workload correctness from an error bound over all noise events.
Size and latency must both improve under the same service contract
before declaring a candidate. Circular security and the exact
evaluation-key exposure remain explicit assumptions.
