# Batch 079 group down-map diagonals by the final output residue

Freeze the algebra and the low-level test before compiling the
new plan. The last FFN operation sums each residue class modulo
the 64 ordinary output features. A weighted contribution to feature
`k` may land at any slot with the desired residue before that sum.
For source slot `s`, period `d` and orbit length `n`, use the small
rotation `shift = (s-k) mod d` and write its weight at
`destination = (s-shift) mod n`. The rotation reads the original
source from that destination. The destination represents feature
`k` because `d` divides `n`. A mask-position and rotation pair
identifies both the original source and the feature, including
wraparound. Over the final residue sum each source is read exactly
once per feature. Off-anchor slots are outside the specified map.
[Earlier ordinary release](072-odd-stride-ordinary-output.md) · [Fhelipe layout transformations](https://doi.org/10.1145/3656382) · [Rotom fixed-step BSGS](https://opencryptology.org/2025/1319/versions/20260428T172000Z.pdf#page=9)

The frozen Lean statement checks both addressing equalities, working
over integers so that the signed offset wraps explicitly.

~~~lean
theorem quotient_destination (d n s k : ℤ) (hd : d ∣ n) :
    let shift := (s - k) % d
    let destination := (s - shift) % n
    destination % d = k % d ∧ (destination + shift) % n = s % n
~~~

Build the quotient map using at most `d` plaintext diagonals for
ordinary hidden slots and for both stride 32 and stride 33. A common
BSGS decomposition over `0..63` uses the rotations already available
to the real position-zero predecessor. The stride-32 plan supplies a
non-coprime control. Use the strong ordinary baseline with the same
quotient applied when assessing a whole-layer stride advantage.

Use the first seven primes from Batch 075 and `N = 32768`. For this
isolated linear qualification, encrypt degree-eight hidden values
from Batch 054 rows `0, 256, 340, 511` with conspicuous deterministic
garbage in unused lanes. Process the stock ordinary map and each
quotient layout at the ordinary W2 scale. Use two separate key draws
and require all physical output slots to match the ordinary complex
reference after the usual real extraction and level-zero collapse
within `5e-4`. Count prepared coefficient storage and the actual bank
for this stage. This test compares only correctness and geometry at
the projection boundary. Predecessor precision and server timing use
their own qualification.

## Decision

All 32 target-ring checks pass under the two secret draws. Each
quotient plan prepares 64 diagonals, down from 127 for the
ordinary stock down map. Its coefficient payload falls from
99,876,864 to 50,331,648 bytes. For the ordinary hidden layout the
serialized isolated-stage bank falls by 33.8%, from 74,454,478 to
49,286,798 bytes. Each full-orbit striped layout needs six more
level-zero folds than the ordinary quotient, and 55,578,974 key
bytes. Stock ordinary, quotient ordinary, stride 32 and stride 33
have respective maximum complex errors `1.022e-5`, `1.161e-5`,
`9.194e-5`, and `8.207e-5`. All ordinary features appear at every
physical representative of their residue. The isolated ciphertexts
retain their own input logical tags. Cross-layer metadata retagging
and timing stay in the future composite test.

Lean verifies the wrap and both residues for all supported integer
coordinates. An independent exact test assigns all 11,008 actual
dyadic W2 weights at distinct mask coordinates and compares the
ordinary projection through multiple orbits. The compiled slot
layout is also robust in the reported probe against large
deliberate non-anchor values. Keep the quotient for both future
arms. Any full-layer key comparison must charge the actual prefix
union and use the stronger ordinary quotient.
[Raw encrypted observations](../../benchmarks/batch-079-output-residue-quotient.json) · [Independent exact and backend review](../reviews/batch-079-independent.md)

~~~sh
mkdir -p .check/b079
(cd experiments/quantized && GOMAXPROCS=1 \
  MOLLU_STORIES_FFN_FIXTURE="$PWD/../../.check/b054/encrypted-fixture.json" \
  MOLLU_STORIES_QUOTIENT_DOWN_RECEIPT="$PWD/../../.check/b079/quotient.json" \
  go test -mod=readonly -p=1 -count=1 -run '^TestBatch079Quotient(Indexing|Down)$' -v)
~~~
