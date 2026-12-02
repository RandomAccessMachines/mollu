# Batch 070 independent review

The inherited striped arm meets the frozen numerical, latency and
key-size thresholds in the diagnostic campaign. Its paired median
server latency is 19.28% lower, all ten key-block medians favor it,
and serialized evaluation keys are 41.85% smaller. Both arms keep
the same ciphertext wire sizes. Timing was collected without a
cooperative reservation and with other sampled process activity.
The evidence covers a semantic release of the same 64 values from
different physical slots.
[Qualification](../../benchmarks/batch-070-inherited-ffn-qualification.json) ·
[Timed receipt](../../benchmarks/batch-070-inherited-ffn-m1max.json) ·
[Manifest and timing replay](../../benchmarks/batch-070-inherited-ffn-replay.json)

I reconstructed the layout independently of the Go schedule and
inspected the run contract against the pinned Lattigo v6.2.0 source.
The input word at physical slot `s` is `x[s mod 64]` in the ideal
embedding. With 256 logical slots in the degree-16,384 standard ring,
the encoder uses `Y = X^32`. The powers-of-five ordering therefore
repeats the 256 logical words across the full 8,192-slot orbit, and
the supplied logical words already repeat every 64 slots. A positive
rotation `k` reads `(s+k) mod 8192`. The code changes only a copied
metadata view of the input before evaluating across the full orbit.
Physical encryption noise is still present outside the logical view.
[Frozen layout](../batches/070-inherited-striped-ffn.md) ·
[Go evaluator](../../experiments/quantized/stories_ffn_inherited_test.go) ·
[Pinned CKKS rotation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L1188-L1205) ·
[Pinned sparse embedding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/utils.go#L186-L245)

For even rows the first half of each input pair precedes the second.
For odd rows the input order is reversed and the public weights are
swapped. Doubling the sliding window with positive shifts recovers
exactly the intended dot product at every row anchor. Windows between
anchors can span two rows, including the wrap from the last padded
row to row zero. Every nonzero down-map diagonal has a multiple of 32
as its offset and a row anchor as its destination. It reads only
anchors in the ideal arithmetic. CKKS mask quantization and operation
errors can leak across slots, so the physical-output test matters
independently of the ideal identity. The Lean statement covers the
parity and periodicity of the anchor dot product. The rotation tree,
slot encoding, down-map correspondence and decoded CKKS error have
separate executable evidence.
[Lean identity](../../Mollu/StripedAffine.lean) ·
[Down-map construction and checks](../../experiments/quantized/stories_ffn_inherited_test.go)

## Independent exact replay

The following integer-ring probe uses 32 cases and includes a cubic
activation and independent dense down map. It exercises 50,574
genuine non-anchor differences, 331 nonzero windows in the last
padded row and 3,253 anchor mismatches when either the weight swap or
rotation direction is wrong. Perturbing all non-anchor activations
leaves the exact released vector unchanged in every case.

~~~sh
python3 - <<'PY'
from hashlib import sha256
from random import Random

rng = Random(704924)
digest = sha256()
off_anchor = wrong = pad_wrap = 0

def rotate(words, k):
    k %= len(words)
    return words[k:] + words[:k]

def activate(t):
    return t**3 + 2*t + 7

for m in (2, 4, 8, 32):
    width = 2*m
    rows, hidden = 4*width, 3*width-1
    period, slots = m*width, m*rows
    for _ in range(8):
        x = [rng.randrange(-5, 6) for _ in range(width)]
        w = [[rng.randrange(-5, 6) for _ in x] if j < hidden else [0]*width
             for j in range(rows)]
        down = [[rng.randrange(-4, 5) for _ in range(hidden)] for _ in x]
        words = x*(slots//width)
        other = rotate(words, m)

        def fold(swap=True, direction=1):
            terms = []
            for s, val in enumerate(words):
                j, i = divmod(s, m)
                a, b = w[j][i], w[j][i + m]
                if swap and j % 2:
                    a, b = b, a
                terms.append(a*val + b*other[s])
            output = terms[:]
            for i in range(m.bit_length()-1):
                output = [a+b for a, b in zip(output, rotate(output, direction*(1 << i)))]
            return terms, output

        terms, projection = fold()
        assert projection == [sum(terms[(s+i)%slots] for i in range(m)) for s in range(slots)]
        dots = [sum(a*b for a, b in zip(row, x)) for row in w]
        assert projection[::m] == dots
        off_anchor += sum(projection[s] != dots[s//m] for s in range(slots) if s%m)
        pad_wrap += sum(bool(y) for y in projection[(rows-1)*m+1:])
        wrong += sum(a != b for a, b in zip(fold(swap=False)[1][::m], dots))
        wrong += sum(a != b for a, b in zip(fold(direction=-1)[1][::m], dots))

        def anchored_down(values):
            out = [0]*slots
            for h in range(hidden):
                for k in range(width):
                    s = h//width*period + k*m
                    d = (h%width-k)*m
                    out[s] += down[k][h]*values[(s+d)%slots]
            for step in (period, 2*period):
                out = [a+b for a, b in zip(out, rotate(out, step))]
            return out

        activated = list(map(activate, projection))
        z = anchored_down(activated)
        wanted = [sum(c*activate(y) for c, y in zip(row, dots)) for row in down]
        assert z == [wanted[(s%period)//m] if s%m == 0 else 0 for s in range(slots)]
        assert z == anchored_down([y if s%m == 0 else y+rng.randrange(1, 10**9)
                                   for s, y in enumerate(activated)])
        digest.update(str(z).encode())

assert (off_anchor, wrong, pad_wrap) == (50574, 3253, 331)
assert digest.hexdigest() == 'efecc5624317da7c8fb441bfad550eee6a82b3f022dd97370c296802f9eeedd6'
print(off_anchor, wrong, pad_wrap, digest.hexdigest())
PY
~~~

## Key union and workload scope

I rebuilt the diagonal support from the pinned weights. The ordinary
projection wraps its offsets modulo 64 while the ordinary down map
uses the signed offsets `−63…63` in a 256-slot orbit. Both select
BSGS width 8. The striped down map scales those signed offsets by
32 in an 8,192-slot orbit and selects BSGS width 256. It has 15
nonidentity giant steps and seven nonidentity baby steps. The 32-slot
baby step reuses the level-six input-fold key. Conjugation uses
level one in both arms. The striped collapse at shifts 2,048 and
4,096 uses level-zero keys. The resulting Galois inventory is the
union by identity and maximum active cap, with a common level-five
relinearization key in the coefficient totals.
[Prior fixture](../../benchmarks/batch-069-single-query-qualification.json) ·
[Pinned BSGS split](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go#L297-L369)

Every reconstructed Galois identity and cap agrees with both
receipts. Actual serialization is stable across all key blocks.
The preparation count includes pre-encoded affine operands and the
127 W2 diagonals. These byte counts describe per-arm payloads.

| Arm | Galois keys by cap | Modeled key coefficient bytes | Serialized key bytes | Prepared coefficient bytes |
| --- | --- | ---: | ---: | ---: |
| Diagonal E′ | 14 at 6, 9 at 1, 2 at 0 | 231,735,296 | 231,756,414 | 117,047,296 |
| Striped | 6 at 6, 22 at 1, 2 at 0 | 134,742,016 | 134,755,974 | 51,773,440 |

The paired block uses one fresh encryption for both arms on the
same input secret. It generates the actual evaluation banks
independently under that secret. Input creation and fingerprinting
are outside online time. The semantic release comparison charges
both arms' output serialization, decryption and extraction. The
striped ciphertext requires an 8,192-slot decode. Its 64 recovered
features agree semantically with diagonal E′, whose 256-slot tag
has the ordinary period and positions needed by the next layer.
An encrypted successor that expects the ordinary layout requires
additional evidence, including any conversion or replacement
consumer. The fixture begins at a freshly encrypted format boundary.
Predecessor execution and refresh remain open.
[Campaign runner](../../experiments/quantized/stories_ffn_inherited_campaign_test.go)

## Qualification and pairing

I matched qualification and timing to the source bundle and binary
digests, then matched result hashes, run UUIDs, child PIDs and
execution intervals to the two observer records. Qualification
evaluated rows 0–15 and 256–271. The largest complex projection
and final qualification errors were respectively `1.801e-6` and
`1.966e-4` across both arms. For the striped arm the largest
observed non-anchor gate magnitude was 0.8051. Its own final
qualification error stayed below `1.124e-4` across the full
physical orbit, including the required zeros. Timed worst-case
absolute complex error was `9.751e-5` and the largest per-row
relative model error stayed below 2.93%. All cohort relative
aggregate errors stayed below 0.72%. These are recorded samples.

I verified the prescribed order in each block, warmups on rows
16–25, and two fresh common ciphertexts on rows 272–291 per
paired block. Each row fingerprint agrees across its pair.
The source checks the fingerprint after each arm. All run
endpoints satisfy the degree-one, level-zero and scale-2^34
contract, with 1,835,422 input and 262,462 output bytes.
The stage spans sum exactly to each recorded online time,
and response codec, decryption and decode complete the release
span. The twenty matched observations are grouped under ten
independent secrets. Quartiles describe the sample spread.

| Endpoint | Diagonal median ms | Striped median ms | Median paired ratio | Ratio IQR | Median paired saving ms | Favorable blocks |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Server | 215.301 | 173.853 | 0.807240 | 0.802990–0.809684 | 41.473 | 10/10 |
| Through release | 215.625 | 174.369 | 0.808461 | 0.804177–0.810888 | 41.251 | 10/10 |

The server ratio ranges from 0.762846 to 0.825553. Order-stratum
medians are 0.805427 with diagonal first and 0.809376 with
striped first. The online improvement comes from the projection,
whose median falls from 125.352 to 83.813 ms. Activation and
down-map medians remain close. Median client decode increases
from 0.164 to 0.357 ms. The process retained both arms and peaked
at 798,507,008 bytes through the timed campaign. That peak is a
whole-process high-water mark. The observer has 36 active samples
with a largest gap below 0.531 s, and records Activity Monitor,
Chrome and `sysmond` activity. The run supports a diagnostic
paired comparison on Darwin ARM64 with Go 1.25.2.
[Qualification process receipt](../../benchmarks/batch-070-inherited-ffn-qual-process.json) ·
[Timing process receipt](../../benchmarks/batch-070-inherited-ffn-process.json)

## Novelty and continuation scope

The meaningful distinction from the row-packed reductions in
HELiKs and GWAS is the use of the predecessor's periodic input
and the parity-dependent two-plane weight assignment to make one
nonlinear shard. Layout compaction and preserving physical inputs
between encrypted operators are already compiler concerns. The
conclusion is specific to this matched CKKS block. Joint evaluation
transcript security and uniform numerical error remain unresolved.
[HELiKs §4](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7) ·
[Packed GWAS](https://arxiv.org/abs/1902.04303) ·
[Fhelipe §5](https://people.csail.mit.edu/devadas/pubs/pldi24_fhelipe.pdf#page=10)
