# Batch 281 · Independent wider-energy review

The two native key draws at source
`43fea895bcbf6e05821569f9b5f10a28c9f40631` qualify both
producer layouts under the frozen gates. The raw receipt
SHA-256 is `4ecac0c3feff3c2caf1afa69ee67604628b0c6b442bc6172cf0ecb8b7dedb539`.
The independent replay rechecked the full residual readouts,
the signed int64 chart and pre-fold arrays, prepared and
model errors, paired norms, off-support errors and the
strict doubled-principal radius. The 19 bank objects per draw
have 38 distinct seeded hashes across the two draws.
[Frozen protocol](../batches/281-wide-energy-spec.md)
· [Native receipt](../../benchmarks/batch-281-wide-energy-raw.json)

The exact paid rescale request keeps
`D=2^51·741451/q2` as the effective square scale. The chart
uses `S=7·D²·2^19/q1`, about `9.39513e8`. The strict clone
starts at Q0 with scale `2^30`; `q0/(8·2^30)` is strictly
between `1.5` and `2.5`. Pinned ScaleDown rounds to multiplier
two and keeps Q0 with scale `2^31`. Both scaled chart radii
remain below `0.085794` in both draws. The byte-level replay
recomputes the phase identity from the recorded centered
arrays. The native test supplies the component word checks.

I summed all 64 signed negacyclic automorphisms directly on
each saved pre-fold phase. The largest centered differences
from the native fold were 2,361 and 2,863 counts for B and C
in draw zero and 2,206 and 2,116 in draw one. At B279 they
were 2,323 and 1,768 counts. These comparable counts have
very different significance at a chart scale about 1,036
times larger. The comparison changes both q0 and the paid
multiplier and uses separate key draws. It identifies a passing
joint parameter intervention. It leaves single-factor causal
attribution unresolved. [B279 review](batch-279-independent.md)

The separate N16384 candidate uses the largest splitting
primes below `2^34` and `2^49`, `17179672577` and
`562949952798721`, unchanged q1 and twelve scalar limbs, and
P0. I reproduced the exact product test `QP<2^430`. The
products have binary logs about `428.163772` and `430.163775`
for this choice and the next nominal pair, respectively.
The public encoder log for `F=2^20` reports all 3,932,160 Q
and 262,144 P words nonzero, with slot peak
`1.059650256e-7`. That peak agrees with the original gain
`F/(18q0)` and the factor's `1/32` normalization. The
same log checks the B278 zero and nonzero controls.
[Public probe source](../../experiments/quantized/stories_b281_cts_encoding_test.go)
· [Public probe log](../../benchmarks/batch-281-public-cts.log)

The result establishes sampled N8192 producer accuracy and
nonzero public transform encoding for the priced high basis.
Encrypted CtS, ring and basis transitions, periodic evaluation,
the residual join and security relative to a full incumbent
remain separate obligations. This review ran the exact Python
replays without new ciphertext execution or timing.

```sh
set -o pipefail
python3.12 -B -m experiments.replay_b281_wide_energy \
  | diff -u benchmarks/batch-281-wide-energy-replay.json -
```
