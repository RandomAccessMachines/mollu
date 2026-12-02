# Batch 072 independent review

The odd-stride arm returns the same ordinary encrypted slot layout
as diagonal E′ and passes the sampled numerical contract. Its paired
median server latency was 22.03% lower in the diagnostic campaign,
all ten key blocks favored it, and serialized evaluation keys were
40.04% smaller. Request and reply lengths agree. The timing window
had no cooperative reservation and recorded other active processes.
[Timed receipt](../../benchmarks/batch-072-odd-stride-ffn-m1max.json) ·
[Replay](../../benchmarks/batch-072-odd-stride-ffn-replay.json)

## Exact layout and the narrower obstruction

At stride 32 the nonzero W2 slots occupy only two residues modulo
64. Let `T` be the average of the 128 rotations by multiples of
64. If a network `F` of rotations and scalar linear combinations
always returns an ordinary period-64 output, then `F = TF = FT`
on that input domain. The first equality uses the output
contract. The second uses commutation of cyclic rotations.
On stride-32 inputs the image of `T` has dimension at most two.
Thus this network can preserve at most two independent feature
directions. This argument applies to the fixed stride-32 support
and the stated class of postprocessing.
[Previous stride and support](../batches/070-inherited-striped-ffn.md) ·
[Scale-split experiment](../batches/071-ordinary-striped-return-screen.md)

At stride 33, each 32-position window and its 32-slot rotation
jointly visit all 64 features. Multiplication by 33 permutes
the row indices modulo 64 because `33² = 1 mod 64`.
The relabeled W2 destination `33(64g+(33k mod 64))` occupies
residue `k` and stays inside its own group. The three groups
fit with 1,856 physical slots left outside the group allocation.
The seven powers-of-two rotations with base 64 visit all 128
positions of each residue. The sum broadcasts the correct three
partials across the ordinary period. There is one W2 product
scale and one W2 rescale. Operand quantization and switching
errors at other positions can still accumulate in the final sum.
[Frozen construction](../batches/072-odd-stride-ordinary-output.md)

I checked direct diagonals, abstract BSGS and physical BSGS on
twelve exact seeded integer cases with forced nonzero garbage
outside the row anchors. Both BSGS decompositions give the same
result as direct evaluation, including wrapped negative shifts.
Every resulting slot agrees with the independently evaluated dense
down map after the residue sum.

~~~sh
python3 - <<'PY'
from hashlib import sha256
from random import Random

rng = Random(72)
checksum = sha256()
for m in (2, 4, 8):
    width, stride, hidden = 2*m, m+1, 6*m-1
    slots = 1 << (stride*4*width-1).bit_length()
    for _ in range(4):
        x = [rng.randrange(-5, 6) for _ in range(width)]
        w1 = [[rng.randrange(-5, 6) for _ in x] for _ in range(hidden)]
        w2 = [[rng.randrange(-4, 5) for _ in range(hidden)] for _ in x]
        terms = []
        for s in range(slots):
            row, i = divmod(s, stride)
            a, b = s%width, (s+m)%width
            terms.append(w1[row][a]*x[a]+w1[row][b]*x[b] if row < hidden and i < m else 0)
        dots = [sum(a*b for a, b in zip(row, x)) for row in w1]
        assert all(sum(terms[h*stride:h*stride+m]) == y for h, y in enumerate(dots))
        values = [rng.randrange(1, 2**20) for _ in range(slots)]
        for h, y in enumerate(dots):
            values[h*stride] = y**3-y+2
        masks = {}
        for k, row in enumerate(w2):
            for h, weight in enumerate(row):
                s = (h//width*width+(stride*k)%width)*stride
                assert s%width == k
                masks.setdefault(h-s//stride, [0]*slots)[s] = weight
        partial = [sum(v[s]*values[(s+stride*d)%slots] for d, v in masks.items()) for s in range(slots)]
        for factor in (stride, 1):
            groups = {}
            for d, mask in masks.items():
                q, r = divmod(d if factor == stride else stride*d%slots, 4)
                groups.setdefault(factor*4*q, []).append((factor*r, mask))
            total = [0]*slots
            for G, rows in groups.items():
                inner = [sum(v[(s-G)%slots]*values[(s+B)%slots] for B, v in rows) for s in range(slots)]
                total = [v+inner[(s+G)%slots] for s, v in enumerate(total)]
            assert total == partial
        for i in range((slots//width).bit_length()-1):
            partial = [y+partial[(s+(width << i))%slots] for s, y in enumerate(partial)]
        wanted = [sum(w*values[stride*h] for h, w in enumerate(row)) for row in w2]
        assert partial == wanted*(slots//width)
        checksum.update(str(partial).encode())
assert checksum.hexdigest() == '947cd35c2a27f4ed019de6b0fd086465a9c4c2d38888cec91ac46599ce81429f'
print(checksum.hexdigest())
PY
~~~

## Backend geometry and modeled precision

The actual W2 support contains 127 diagonals and 192 distinct
destination positions. I independently enumerated the power-of-two
widths with the declared rotation-count objective and counted the
maximum cap at each physical key identity. Physical width one wins
that count objective. Width 64 uses fewer coefficient bytes because of
cap reuse. Both physical alternatives exceed the ordinary E′ payload.
Abstract widths eight and sixteen tie on total rotations and storage.
Width sixteen wins the declared tie-break on giant rotations.

| W2 geometry | Width | Babies | Giants | Modeled bytes with folds, conjugation and relin |
| --- | ---: | ---: | ---: | ---: |
| Physical count minimum | 1 | 0 | 126 | 302,514,176 |
| Pinned physical choice | 64 | 63 | 65 | 293,076,992 |
| Abstract alternative | 8 | 7 | 15 | 138,936,320 |
| Abstract selected | 16 | 15 | 7 | 138,936,320 |

The Go preparation uses the low bits of each signed abstract
offset as its Euclidean remainder and writes each mask at the
destination plus the giant offset. Pinned `Encode` with `N1=0`
then encodes those already shifted masks in NTT and Montgomery
form. The backend decomposes the common input once, uses lazy
QP babies and a zero-P identity baby, and Montgomery-multiplies
the public masks into both components. A nonidentity giant
lowers its accumulated mask component before switching and
applies the corresponding automorphism to both QP components.
The backend lowers the final two-component accumulator once.
This returns the same product scale before late real extraction
and the one rescale. The implementation uses the established
arbitrary-pair double-hoisted reduction.
[Go backend](../../experiments/quantized/stories_ffn_odd_stride_test.go) ·
[Pinned native reduction](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go#L281-L444) ·
[Repository arbitrary-pair reduction](../../experiments/ckks/batch002_plan.go)

I separately replayed the failed scale-split receipt. Its selected
held-out maximum absolute errors are 0.007316 for direct scatter
and 0.019404 for factored scatter, both at `log2(scatterScale)=15`.
The full-scale D control with ideal scatter has held-out error
`1.891e-7`. The failure concerns the declared public operand
quantization model. The odd-stride screen keeps the full W2 scale
and reaches maximum all-slot errors `1.574e-6` and `1.216e-6` in its
calibration and held-out cohorts. The screen excludes encrypted
arithmetic errors, so its passing classification is admission to
encrypted qualification.
[Failed split receipt](../../benchmarks/batch-071-striped-return-screen.json) ·
[Odd-stride screen](../../benchmarks/batch-072-odd-stride-screen.json)

## Encrypted qualification

Both arms returned the ordinary 256-slot tag at level zero,
degree one and scale `2^34`. The odd-stride arm checks both
the 256 decoded slots and the full 8,192-slot decrypted orbit.
Its largest observed projection and output errors across
qualification were `1.836e-6` and `1.342e-4`, respectively.
The largest observed non-anchor gate magnitude was 0.8484.
The same tested clear-coordinate targets and limits applied to
diagonal E′. I matched each reported giant, baby and fold to
its Galois identity and highest cap. The native relin cap is
five. The odd-stride bank has six level-six, 23 level-one and
seven level-zero Galois keys, with actual key serialization of
138,951,110 bytes. Diagonal E′ serialized 231,756,414 bytes.
[Encrypted qualification](../../benchmarks/batch-072-odd-stride-ffn-qualification.json)

## Paired timing review

I independently matched the qualification and timing receipts to
the compiled source bundle and binary, and both to the observer
records by UUID, child PID, timestamps and artifact digest. I
checked all input hashes, disjoint warmups, expected held-out rows,
key costs, declared block orders and timing partitions. Each
block holds two measured inputs under one fresh shared secret.
The arms have independently generated evaluation-key material and
the same encrypted input bytes. Both client endpoints serialize,
decrypt and decode the same 256-slot tag. Input creation, hashing,
key generation and public-operand preparation are outside timing.
Qualification checks the additional full decode outside the
timed experiment. The same submitted input is checked for mutation
after each arm.
[Runner and timing spans](../../experiments/quantized/stories_ffn_odd_stride_campaign_test.go) ·
[Qualification process](../../benchmarks/batch-072-odd-stride-ffn-qual-process.json) ·
[Timing process](../../benchmarks/batch-072-odd-stride-ffn-process.json)

| Endpoint | Diagonal median ms | Odd-stride median ms | Median paired ratio | Ratio IQR | Median paired saving ms | Favorable blocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Server | 211.814 | 165.377 | 0.779729 | 0.777377–0.780855 | 46.657 | 10/10 |
| Through release | 212.151 | 165.730 | 0.779976 | 0.777700–0.781182 | 46.664 | 10/10 |

The server ratio ranges from 0.762926 to 0.787930. Its order
medians are 0.780187 when diagonal executes first and 0.778955
when odd-stride executes first. These are descriptive sample
statistics. Projection medians move from 125.146 to 83.653 ms,
down-map medians from 47.543 to 42.481 ms, and activation and
decode medians remain close. The client decode stays near
0.163 ms. Prepared coefficients occupy 117,047,296 and
51,773,440 bytes respectively, while the observed prepare times
in this campaign are 45.72 and 207.39 ms. Median allocated bytes
per profiled request, through release, are 31,516,224 and
16,298,864. This process held both banks and peaked at 809,517,056
bytes, so its RSS cannot attribute physical residency to one arm.
The request and reply are 1,835,422 and 262,462 bytes for both.

The largest timed absolute complex error is `1.568e-4`.
Worst timed per-row relative original-model error stays below
2.93%, and aggregate error stays below 0.67%. Every timed sample
meets the frozen scale, degree, level and slot contract. The
observer sampled 36 times with a maximum gap below 0.532 s.
Its records include Activity Monitor, Docker backend, Spotlight
worker and system services. Timing is diagnostic on Darwin ARM64
with Go 1.25.2. Ordinary layout compatibility is established on
these encrypted block outputs. The campaign stops at level zero
and performs no next model block or refresh.

## Prior art and formal scope

Fixed-step BSGS already appears in Rotom §6.2. HELiKs describes
row-based packed reductions, and Fhelipe considers layout
compaction across operators. The contribution under evaluation
is pairing a coprime anchor stride with destination relabeling in
W2 to recover ordinary addresses by a residue sum. The independent
replay and Lean proofs have distinct scopes. Batch 070's parity
identity concerns its even and odd row anchors.
[Rotom §6.2](https://opencryptology.org/2025/1319/versions/20260428T172000Z.pdf#page=9) ·
[HELiKs §4](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7) ·
[Fhelipe](https://doi.org/10.1145/3656382)

I replayed both frozen Batch 072 theorem interfaces and the
wrapped integer witness. `fold_eq_sum` expands the seven positive
rotate/add steps at shifts 64 through 4,096 by instantiating its
function as `f(i) = Y[i mod 8192]`. The 128 shifts visit each
position of the same residue once. The witness has values 2 at
63 and 5 at 8,191, yielding 7 from either starting slot and 0
from slot 8,190. `odd_stride_residue` gives the exact W2 destination
residue for each group and feature, including group 2, feature 63.
The recurrence identifies the ideal sum for the supplied slot
function. Correct W2 support and the resulting release require the
placement rule, with the exact integer probes providing separate
instance coverage. The axiom audit finds only `propext`,
`Classical.choice` and `Quot.sound`. Joint security, uniform complex
precision and Go refinement remain open.
[Frozen statements](../batches/072-odd-stride-ordinary-output.md#frozen-formal-targets) ·
[Lean proofs](../../Mollu/ResidueFold.lean)
