# Batch 057 the two-residue exact FFN fails before its output boundary

Both 58-bit fields recover the frozen integer program in clear
arithmetic. The 256 held-out query positions reproduce all 16,384
centered CRT outputs with 3.68% aggregate and 14.35% worst-row
error against the original pretrained block. At ring degree 8,192,
the two tested BGV profiles pass both encrypted input projections
then fail at the first encrypted square in all 12 lane/key
observations. Both retain the same degree-eight polynomial and
64 input and output coordinates per query. Stop before timing.
The packed integer program remains the exact oracle.
[Protocol](../batches/057-wide-bgv-ffn.md) · [Exact fixture](../../benchmarks/batch-057-stories-ffn-wide-bgv-fixture.json) · [Independent review](../reviews/batch-057-independent.md)

The ordinary rescaled profile uses five input limbs and four
arithmetic drops. The three-limb scale-invariant profile retains
its complete basis through the down map. For both, every input,
gate and up vector matches all 8,192 slot residues. Every first
square disagrees in all 8,192 slots. Each tested profile exposes
one P limb and the actual `log₂(QP)` is approximately 213.00.
The latter profile uses the stock BFV-style tensor and relinearization
with the same BGV codec. The qualifying retained outputs required
to try terminal modulus drops were absent.
[Encrypted CPU receipt](../../benchmarks/batch-057-stories-ffn-wide-bgv-m1max.json) · [Tensor isolation](batch-058.md)

| Endpoint with the invalid BGV reply | Native serialized bytes | Ideal strict coefficient bytes | Serialized evaluation keys |
| --- | ---: | ---: | ---: |
| Two-field standard, five input and one exit per lane | 1,574,264 | 1,036,288 | 123,232,844 |
| Two-field scale-invariant, three input and three exit per lane | 1,574,264 | 1,482,752 | 78,661,964 |
| Passing blocked complex-step CKKS | 2,097,884 | 1,245,184 | 246,437,750 |

Only the CKKS native reply is an admissible output in this table.
The modeled strict floors count each whole active prime's bit
length. At two retained BGV exit limbs, the ideal floor would be
1,236,992 bytes. One limb per lane is therefore unnecessary for a
small possible strict wire advantage in this geometry. Both sized
replies remain unavailable to these pipelines. The observed bank
sizes are serialized storage. Peak memory and time were outside
the feasibility screen.
[Integer and geometry replay](../../benchmarks/batches-057-059-bgv-replay.json) · [Matched CKKS control](batch-056.md)

## One-limb correctness boundary

When the physical coefficient phase is `T⁻¹ M + E (mod q)`,
the stock decoder multiplies it by T, centers modulo q and
reduces modulo T. If q and T are coprime, Lean proves exactness
if and only if T divides the removed wrap count. The fresh
symmetric zero probes observed 315–391 wrapped coefficients per
ciphertext. The exact coefficient rule agrees with the native
decoder in every probe. All resulting batched slot vectors
differ from zero. The finite native decoder regression also
checks prescribed signed errors, including ±6 and ±7.
[Lean statements](../../Mollu/BGVDecode.lean) · [Pinned encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go)

At the actual first prime `q=2305843009208795137`, for both T
values, `(M,E)=(0,7)` and `(14T−q,−7)` give the same physical
phase. The second plaintext coefficient lies strictly within
the canonical interval. Keeping the mask, secret and remaining
coefficients fixed produces the same full ciphertext for these
two attainable plaintexts. The default fresh coefficient sampler
admits both errors. This rules out uniform full-domain fresh
single-ciphertext decoding at these realized primes, even with
a different decoder. An evaluated output can have a different
error law and constrained support. The failed profiles establish
separate evidence about their actual evaluation paths.
[Sampler source](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go) · [Support derivation and checks](../reviews/batch-057-independent.md)

The deployment uses independent dense ternary secrets for the
plaintext lanes and the pinned fresh Gaussian error sampler.
Each lane exposes its own rotations and relinearization key at
the recorded Q/P basis and demand caps. The ordinary-LWE table
provides a screening budget. The complete related-key exposure
and security equivalence with the CKKS arm remain unresolved.
Modulus dropping, wide exact BGV and BFV tensoring have direct
precedents. The contribution here is the scoped boundary check
and a recorded failed transfer under actual encrypted arithmetic.
[BGV](https://eprint.iacr.org/2011/277) · [Kim, Polyakov and Zucca](https://eprint.iacr.org/2021/204) · [Security guidelines, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

## Reproduction

Use the pinned Batch 054 capture. Each command writes a new
receipt under fresh entropy. The diagnostic test exits successfully
when it records valid observations, including the intended
negative outcomes. The fixture carries a floating model reference
and is byte-bound to the archived capture and demonstrated local
numerical environment. The exporter checks fidelity separately and
records it in the new receipt. The repository gate replays the
archived integer and ciphertext evidence.
[Checkpoint capture](batch-054.md#replay)

```sh
mkdir -p .check/b057
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_ffn_wide_bgv .check/b054/fresh/stories260k-ffn-trace.json \
  --output .check/b057/wide-bgv-fixture.json \
  > .check/b057/fixture-replay.json
root="$PWD"
qgo="$root/experiments/quantized"
(cd "$qgo" && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o "$root/.check/b057/quantized.test")
export MOLLU_WIDE_BGV_FIXTURE="$root/.check/b057/wide-bgv-fixture.json"
export MOLLU_WIDE_BGV_SOURCE_SHA256="$(cat "$qgo/stories_ffn_wide_bgv_test.go" \
  "$qgo/stories_ffn_field_jet_test.go" | shasum -a 256 | cut -d' ' -f1)"
GOMAXPROCS=2 MOLLU_WIDE_BGV_RECEIPT="$root/.check/b057/wide-bgv-replay.json" \
  "$root/.check/b057/quantized.test" -test.v -test.run '^TestBatch057WideBGV(Decoder)?$'
python3 -m experiments.stories_ffn_bgv_replay | diff - benchmarks/batches-057-059-bgv-replay.json
```
