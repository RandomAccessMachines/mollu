# Batch 199 · The one-digit kernel cannot rotate direct F20 codes

In the pinned native extended blind rotation, the
low-amplitude LUT stays at its body-only rotation.
All six changed-mask cases fail to reach the intended
sign. The same realized keys rotate the high-amplitude
control correctly. At the fixed gadget base, the
first digit count that can act on any F20 half-scale
codes moves the B197 two-lane bank above its budget
before the return. [Frozen protocol and correction](199-low-code-rotation-spec.md) ·
[Native receipt](../../benchmarks/batch-199-low-code-rotation-raw.json) ·
[Exact replay](../../benchmarks/batch-199-low-code-rotation-replay.json)

## First and later updates

The pinned decomposition uses nearest rounding to a
last gadget grid of $2^{46}$ for one base-$2^{18}$ digit.
The retained digit is zero for centered words in
$[-2^{45},2^{45})$. The sufficient strict bound
$|a|<2^{45}$ survives negacyclic sign changes during
the initial body rotation. Every F20 table entry
with magnitude at most half-scale satisfies it.
The initial masks are zero. The first external
product sees all-zero digits. Consequently the
mask stays zero and the body stays at its public
rotation. The same argument covers every subsequent
block and the optimized final chunk. It covers this
direct low-code encoding with the pinned truncation
and zero-mask initialization. Other representations,
gadget bases and preparatory transformations remain
separate. [Pinned decomposition](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/decomposer.go) ·
[Pinned updates](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go)

With two base-$2^{18}$ digits the positive zero
threshold is still $2^{27}$. Three digits give
threshold $2^9$, so some F20 inputs can then produce
a nonzero digit. Under B197's ordinary mask-seeded
two-lane geometry, two digits cost 56,360,960 B and
three cost 84,541,440 B, against 46,141,302 B before
return. Both miss even with known-zero rows removed.
This is a price screen for the declared bank. It
does not establish that any larger-digit path reaches
the full accuracy contract. [B197 replacement budget](197-shared-mask-cohort.md)

## Native fault isolation

The diagnostic uses degree 512, rank three, a 16,384
coefficient LUT and three one-of-three input blocks.
It uses deterministic bodies and grid-aligned masks
with a known synthetic source selector. Both amplitudes
share one realized BRK within each of two independent
destination draws. The experiment
exercises a nontrivial cross-chunk rotation in the
first, middle or last block and a zero-mask control.
The low arm keeps the complete initial chunk body and
all 1,536 output mask words are zero. The high control
reaches the intended phase in all eight cases, with
maximum absolute code error 509,069,056 at amplitude
$2^{47}$, within the frozen $A/256$ gate. This control
does not establish usable precision in the actual
application gain or successful conversion to CKKS.

The first archive used an aliased short LWE key and
made the destination polynomial and Fourier views
inconsistent. Independent review found the defect.
The corrected fixture allocates a separate selector
and repeats both key draws. The original archive
remains disqualified. There was no timed comparison
or matched security study. [Disqualified archive](../../benchmarks/batch-199-invalid-key-alias.json) ·
[Independent review](../reviews/batch-199-independent.md) ·
[Local verification](../reviews/batch-199-verification.md)

The corrected source was `0f6458f` on macOS ARM64
with Go 1.25.2. The receipt binds the driver and the
test executable by SHA-256. Use a new output path
for fresh entropy.

```sh
mkdir -p .check/b199
export GOMAXPROCS=2 GOMEMLIMIT=4000MiB GOGC=100
export MOLLU_B199_RECEIPT="$PWD/.check/b199/native-fresh.json"
python3 tools/research_resources.py run --owner mollu-b199-native --kind experiment \
  --cpu 2 --ram-mib 6144 --scratch-mib 1024 --wait-seconds 60 -- \
  go -C experiments/quantized test -p=2 -count=1 -v -run '^TestBatch199LowCodeRotation$'
python3 -B -m experiments.low_code_rotation | diff - benchmarks/batch-199-low-code-rotation-replay.json
```
