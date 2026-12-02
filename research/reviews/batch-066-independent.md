# Batch 066 independent review

The single-product shared-translation layout fails the exact footprint
comparison for the recorded 32-query Stories260K projection. The rounded
screen also fails at degree 16,384 for every tested in-capacity cell.
These results close the proposed direct replacement at the measured
shape. A wider quantized layout or a different input/output encoding
remains open.
[Frozen geometry and screen](../batches/066-single-convolution-ffn.md) ·
[Recorded results](../../benchmarks/batch-066-stories-ffn-convolution-footprint.json)

## Orientation and formal scope

For a probe from source query `b` to output query `a`, the only tap
occurs at `(Y(j)+U(a))−(X(i)+U(b))` modulo the degree.
If `d(p)+U(a)=d(q)+U(b)`, that probe for feature/output pair `p`
therefore sees `K(d(q))`. Its sign can flip because of wrapping or
public input/output signs. A nonzero tap remains nonzero, contradicting
isolation for `a≠b`. When `a=b`, cancellation and injectivity
identify the two feature/output pairs. The Lean proof uses that
orientation and matches the frozen statement. It assumes `d` injective
and every designated `K(d(p))` nonzero. The distinct nonzero sign
classes force those conditions in any exact layout of this checkpoint.
The rounded screen uses
the mathematical argument on representative active taps. The Lean
statement itself assumes exact zero interference, with the algebra of
negacyclic signs and the checkpoint count supplied separately.
[Frozen Lean interface](../batches/066-translation-packing-spec.md) ·
[Lean implementation](../../Mollu/TranslationPacking.lean)

I independently checked all 16 cross- and within-query basis probes
in a rotated version of the degree-eight witness that crosses the
negacyclic wrap. The product uses input/output shifts `3,7` and
extracts from signed monomials. The resulting two by two maps are exact
and their cross terms are all zero. Each cross probe selects a single
term. Wrapping merely negates it.

## Checkpoint and precision replay

I decoded the two weight matrices from the pinned little-endian
binary32 buffer as numeric tuples, using lexicographic maximum of each
pair and its negation for the common-sign class. The weight SHA and
sorted pair-code SHA reproduced. There are 11,006 distinct nonzero
gate magnitudes, 11,007 up magnitudes, and 11,008 distinct nonzero
paired classes. Even counting independently signed branches by the
pair of absolute magnitudes leaves all 11,008 pairs distinct.

The exact result requires 352,256 coefficients, or degree 524,288
in the declared power-of-two setting. The native one-limb input uses
at least 8,388,608 bytes if both components are sent as 64-bit words.
The 2,752,512-byte tight figure uses a conservative 21-bit word
requirement from `q≥2N+1`. Trial division found the smallest prime
of the required form at 7,340,033, which would require 23-bit words
and 3,014,656 bytes. The measured comparator's total request and
reply use 2,097,884 bytes. This comparison concerns explicit
two-component formats. Seeded transport, other representations,
different deployment moduli, and deeper inference have separate costs.
[Measured comparator](../batches/061-real-ci-timing.md)

I replayed all 49 numerical cells by reading the pinned traces and
using independently written FP64 tensor contractions on NumPy 2.3.5.
Python integer rounding reproduced every class count. Both metric
components and worst-row indices agreed with the archive. Among the
28 cells with at most 512 common-sign classes, zero passed
calibration. The selected `(32,32)` cell has 332 classes and
misses the held-out gate at 7.489% aggregate and 29.539% worst row.
The 1,562-class `(128,64)` cell passes at 3.429% and 12.287%, with
a necessary degree of 49,984, or 65,536 after dyadic rounding.
This count is a necessary bound. A feasible larger layout requires
a new construction and a measured comparison.

As a supplemental check, treating gate and up signs independently
raises the number of in-capacity cells to 34. Zero pass calibration
under this more permissive count. The minimum among the cells passing
calibration is 977 absolute pairs at the same scales `(128,64)`.
This strengthens the grid decision while leaving quantizers outside the
grid, per-row scaling, and mixed encodings open. The finite calculation
uses real SiLU with the original down projection. It establishes no
encrypted precision or latency result.
[Weight and model runner](../../experiments/stories_ffn_convolution_footprint.py)

Cheetah's fully connected protocol obtains matrix-vector inner
products in selected coefficients, extracts LWE ciphertexts and
continues via shares. Iron's Theorem 4.1 uses the full
`queries × inputs × outputs` construction and Algorithm 1
tiles and decrypts into shares. Those are direct prior art for the
packing geometry and alternatives for a different privacy interface.
The result here applies their geometric setting to this exact
checkpoint and tests one quantization family. It supplies no new
encryption assumption or performance claim for those protocols.
[Cheetah Figure 2 and Proposition 1](https://eprint.iacr.org/2022/207.pdf#page=7) ·
[Iron §4.1](https://proceedings.neurips.cc/paper_files/paper/2022/file/64e2449d74f84e5b1a5c96ba7b3d308e-Paper-Conference.pdf#page=5)

## Independent exact replay

```sh
python3 - <<'PY'
from hashlib import sha256
from itertools import product
from pathlib import Path
from struct import pack, unpack_from

raw = Path('.check/b050/stories260k-ffn-weights.f32le').read_bytes()
assert sha256(raw).hexdigest() == 'c266b296ab25327db55c088bc9ce93411e606786c74499e2170cee2e6e70c9aa'
gate = unpack_from('<11008f', raw, 4*64)
up = unpack_from('<11008f', raw, 4*11072)
pairs = {max((g, u), (-g, -u)) for g, u in zip(gate, up) if g or u}
assert len(pairs) == len({(abs(g), abs(u)) for g, u in zip(gate, up) if g or u}) == 11008
codes = sorted(tuple(int.from_bytes(pack('<f', x or 0.0), 'little') for x in p) for p in pairs)
assert sha256(b''.join(pack('<II', *p) for p in codes)).hexdigest() == 'aa2f38bbf4bb299eef9d5533892a85c2dece3ed0f6c55e3c18ad5652c10a7175'

for b, i in product(range(2), repeat=2):
    x = (1, 0)[i] + (3, 7)[b]
    coeffs = [0]*8
    for d, tap in enumerate((1, 2, 3, 4)):
        e = d+x
        coeffs[e % 8] += (-1)**(e//8) * tap
    for a, j in product(range(2), repeat=2):
        y = (1, 3)[j] + (3, 7)[a]
        assert (-1)**(y//8) * coeffs[y % 8] == (((1, 2), (3, 4))[j][i] if a==b else 0)
PY
```
