# Batch 305 independent review

The public headroom screen selected original m96 and recentered m166.
Recentered m166 passed the unchanged 0.25 complex-error gate on all
four encrypted draws across the two fixed evaluation packets. Original
m96 passed three draws and failed one. The evidence qualifies a stronger
CI comparator on these packets and leaves timing and matched security
open. A separate exact constant-packet witness below excludes a uniform
claim for arbitrary packets at m166.

I reviewed specification `f39672d27b65b3baa68958f848e8b9541d348f27`
and native source `18a38c362fa435f92f47812376e59edf48e9980b`. I
independently rebuilt the ordered training, synthetic-public,
B301 mixed and fresh-synthetic features from the hashed archives and
little-endian SHA ordinals. All four hashes matched and the four
sets had zero pairwise feature-row overlap. The training panel repeats
765 archived rows. I recalculated the learned score means and centered
second moments with exact integers and fractions and searched through
all candidate integer centers between the two means, including their
adjacent integers.

## Why the screen works

For panel means u and v, the maximum DC magnitude after subtracting c
is `|u-v|/2 + |c-(u+v)/2|`. An integer nearest the midpoint
minimizes it. The prescribed tie policy yields
`[518,312,259,203,1209,201,322,410,352,589]`.

In the ideal full-slot CI embedding, the stored coefficient basis is
`1` and `X^j+X^(-j)` for `1 <= j < N`. Choosing one root from each
conjugate pair permutes the N angles
`theta_k = pi*(2*k+1)/(2*N)` up to reflection. The cosines for distinct
nonzero j are orthogonal, have squared norm N/2 and sum to zero.
The inverse coefficient is `(1/N)*sum_k y_k*cos(j*theta_k)` for
nonzero j, so its squared magnitude is at most `Var(y)/2`.
The constant coefficient is the mean. Public recentering therefore
changes only the ideal DC term. Server bias subtraction and client
addition preserve each integer score and reuse the existing operations.
The frame contract commits to the model digest, ordered centers and
selected multiplier.

My independent exact binary scale cascade reproduced all twelve ideal
enclosure decisions. Original m96 has ideal peak about 0.228126 Q0,
and original m112 already reaches 0.422632 Q0. Recentered m166 has
an ideal upper enclosure about 0.137917 Q0. The limit is 0.375 Q0.
The native screen reconstructs centered coefficients over the full Q
basis before applying this limit. I independently compared its 48
minimum/maximum witnesses against direct inverse cosine evaluation in
the native powers-of-five slot order. The largest difference was eight
integer words, with matching admission decisions. The realized native
public peak for recentered m166 was about 0.070865 Q0. This is a
finite public headroom screen.

## Encrypted evidence

I recomputed the original integer targets and complex distances for
all reported peak witnesses and checked the gate counts and frame
lengths for all eight recorded draws. The CI configuration uses
N = 4,096, the same three Q primes, empty P, and zero evaluation keys.
The prepared layers use the selected scale and the release adds
the corresponding centers. The driver generates fresh keys per draw.
The archived request and reply IDs are distinct. Each round trip checks
equal metadata and coefficient words with independent coefficient
backing. Both profiles use 6,946,848 request and 1,484,832 reply bytes.

All four recentered draws passed. Their largest hidden and final errors
were 0.0004110473242 and 0.0922202563315. The first layer of the original
also passed all draws. The original's second fresh-synthetic draw had
one out-of-gate final coordinate, slot 1522 column 9, with error
0.3993766839285 against exact score 2207. All eight draws had zero
nonfinite or wrong-rounded coordinates. The native log's success
indicates the diagnostic collection completed. The raw receipt
preserves the original precision refusal. No performance result
follows from this correctness run on Darwin arm64, Go 1.25.2.

## Constant-packet counterexample for m166

The legal row at zero-based ordinal 2 of
`mollu/b305/encrypted-check/v1` has original score 7175 in column 4.
Its recentered score is 5966. Repeating that row over all 4,096 slots
makes the intended ideal phase constant. At the frozen m166 final
scale, the sole ideal coefficient is about 0.52267113 Q0 and exceeds
the centered Q0 radius.

This also excludes every centered ideal phase at the all-slot tolerance
on this packet. After subtracting the public center, an all-slot error
at most 1/4 requires real mean at least `5966 - 1/4`. The ideal decoder's
mean equals its centered constant coefficient divided by the final scale.
The positive numerator in the exact inequality below rules out that
mean under the fixed Q0 representation. It leaves the mixed evaluation
packets unchanged and supplies neither a binary64 enclosure nor an
encrypted observation on the repeated packet.

```sh
python3.12 -B - <<'PY'
from fractions import Fraction as F
from hashlib import sha256
import json
from pathlib import Path

raw = Path("benchmarks/batch-046-learned-two-stage-model.json").read_bytes()
assert sha256(raw).hexdigest() == "ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab"
model = json.loads(raw)["model"]
seed = sha256(b"mollu/b305/encrypted-check/v1" + (2).to_bytes(8, "little")).digest()
word = int.from_bytes(seed[:16], "little")
x = [(word >> (2*j)) % 4 for j in range(64)]
d = [(x[j]-x[(j+1) % 64])**2 for j in range(64)]
a, b = model["first"], model["second"]
h = [a["bias"][j]-a["centers"][j]
     + sum(a["linear"][j][k]*x[k]+a["edge"][j][k]*d[k] for k in range(64))
     for j in range(10)]
score = b["bias"][4] + sum(b["linear"][4][j]*u+b["square"][4][j]*u*u for j,u in enumerate(h))
assert score == 7175
scale = F(61054075535097315408522599734567719467, 2417851639229258349412352)
q0 = 288230376150876161
excess = 2*scale*(score-1209-F(1,4))-q0
assert excess == F(63136829589903922700116608184220938159677, 4835703278458516698824704)
assert excess > 0
PY
```

## Reproduction

```sh
python3.12 -B -m experiments.stories_b305_ci_recenter --archive .check/b040/optdigits.zip --verify
python3.12 -B -m experiments.replay_b305_ci_recenter --verify
```

Raw SHA-256 `c3a3cbdb13e40f4665b15340ac189459c9d08d3badf2b02f7eff370dc1f13494`.
This review used independent exact arithmetic, approximate direct inverse
embedding for the native extrema, and replay of the archived Go run.
The useful next comparison can test this stronger CI comparator against
the exact BGV baseline under the frozen fixed-packet contract. The
homogeneous witness leaves an independent representation obligation
for a deployment with unrestricted input packets.

[Frozen specification](../batches/305-ci-recenter-spec.md) ·
[Exact public receipt](../../benchmarks/batch-305-ci-recenter-exact.json) ·
[Native receipt](../../benchmarks/batch-305-ci-recenter-raw.json)
