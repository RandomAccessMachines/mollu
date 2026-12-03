# Batch 108 proportional torus return to an odd plaintext field

Frozen on 2026-12-03 KST at `f587356` before sampling. The
passing Batch 106 bank uses phase `x = M m/t + e mod M`, where
`M = 2^64`, `m` is the signed table word, and the four `t` are
`2^18, 2^18, 2^16, 2^14`. Test direct proportional switching into
an odd BFV-style field representation without a real scalar decoder.
CHIMERA already gives functional torus-to-BFV switching and HERMES
already provides keyed ring packing. The question here is whether the
already executed dyadic table can enter an odd SIMD field unchanged
and has sufficient remaining precision for useful arithmetic.
[CHIMERA §3.1](https://eprint.iacr.org/2018/758.pdf#page=18) ·
[HERMES §4](https://eprint.iacr.org/2023/1244.pdf#page=15) ·
[Raised source profile](106-raised-cubic-parameters.md)

For a batching prime `p = 1 mod t`, put `lambda = (p-1)/t`.
The intended integer in `p x/M` is `lambda m`, and its residual
is `m/t + p e/M`. This residual must stay inside the chosen rounding
cell. The published phase model does not derive the required margin
from the previous address and coefficient gates. The larger prime
is a deliberate wrap diagnostic. Keep every observed miss.

Use two fresh key draws and the fixed Batch 102 roster of 94 probes
per draw. Blind-rotate with the B106 three-digit parameters. Use
`AsLWECiphertextTo` to obtain both samples from each of the two
accumulators. Invert their common negacyclic mask into one rank-one
polynomial and use their two known body coefficients. The remaining
body coefficients are zero. Reject any pair whose masks disagree.
Proportionally round each torus word to a single odd `q`, with ties
upward and reduction modulo `q`. Do not decrypt or re-encrypt at
the boundary. A standard Lattigo evaluation key maps the degree
2,048 result into degree 8,192 with an independently generated
ternary secret. Use one 46-bit requested Q limb and one 42-bit
requested P limb at the destination. Preserve the realized integers.

The ring increase places original coefficients 0 and 1 at 0 and 4.
For each desired coefficient, shift it to zero and use native RLWE
Trace into constants. The resulting ciphertext has a constant
plaintext polynomial when its noise fits the decoding interval.
Require all 8,192 batched slots to agree. Compare fields `786433`
and `5767169` on identical material, with only their metadata and
encoders changed. Set `Scale = -q*lambda mod p`. The pinned backend
first forms the centered representative of `p` times the phase
modulo `q`. As long as the residual is strictly inside `q/2`, this
representative is congruent to `-q*lambda*m mod p`.

Record the original signed torus phase and trusted constant
coefficient phase after the ring switch and Trace. Compare with
the nearest-bin integer obtained by an independent exact division.
The primary transport gate requires exact `m mod p` on every
sample. Also execute two ordinary encrypted field continuations.
Add one as a control with no plaintext-dependent noise growth.
Multiply by two as a minimal linear continuation with a potentially
larger residual. Any decoded wrap is a failed continuation. The
larger-`p` arm and the product diagnostic are allowed to fail. No
precision claim is based on a failed field or an incomplete draw.

Charge the two ring switches, four native constant traces, and the
full distinct key bank sizes. Keep key generation and trusted phase
inspection outside the transport interval. The combined diagnostic
component still excludes CKKS ingress, integer gap powers, complete
field width, the remaining value product and the output map. Record
the worker and realized arithmetic costs without a matched security
or whole-workload timing claim. The extra exposed keys encrypt the
embedded source secret and rotated versions of the independent
destination secret. Their joint security with the source bank
requires separate analysis.

## Observed outcome

The same target ciphertext enters both field decoders. The actual
moduli were `Q = 70368744210433` and `P = 4398046150657`. The
destination key was sampled IID uniform ternary, with native
discrete Gaussian error `(sigma,bound) = (3.2,19.2)`. The deployed
transport would add one source-to-target ring switch key and 13
target Galois keys. Their coefficient storage is 3.5 MiB and
their complete serialization is 3,671,568 bytes per draw. No field
key duplication or relinearization key was needed for the tested
linear operations. These key bytes exclude the source bank.

| Plaintext field | Arm | Draw 0 failed lanes | Draw 1 failed lanes |
| ---: | --- | ---: | ---: |
| 786433 | Transport | 0 / 376 | 0 / 376 |
| 786433 | Add one | 0 / 376 | 0 / 376 |
| 786433 | Fixed-scale doubling | 22 / 376 | 12 / 376 |
| 5767169 | Transport | 177 / 376 | 189 / 376 |
| 5767169 | Add one | 177 / 376 | 189 / 376 |
| 5767169 | Fixed-scale doubling | 332 / 376 | 334 / 376 |

For each lane, every one of the 8,192 decoded slots was checked.
The passing field delivered all 752 exact outputs and additions.
The complete source-and-transport gate failed because draw 0 reached
an upstream address displacement of −11 at `model:490:505:2`.
Both draws met the four source coefficient caps and the sampled
source feature gate. All bridge results include the out-of-window
packet. The fixture still tests selected table words in the direct
transport gate, even when address selection misses the expected
window. [Raw receipt](../../benchmarks/batch-108-torus-residue-bridge-raw.json) ·
[Exact replay](../../benchmarks/batch-108-torus-residue-bridge-replay.json)

For `p = 5767169` the torus phase crossed its rounding boundary
in one lane per draw. The cumulative proportional switch and
ring-switch error peaked below 2,247 Q words and left those counts
unchanged. The subsequent constant Trace added up to 22,135,690 and
21,722,045 Q words, yielding 132 and 150 constant-phase misses.
Some other phase coefficients also crossed their zero-rounding cell.
This led to 75 and 71 nonconstant decoded vectors and contributed to
the full-slot failure counts. For `p = 786433` the maximum normalized
constant residual after Trace was 0.35535 and 0.32481, within the
0.5 limit. Native scalar doubling doubles the raw phase at the same
metadata. On `model:259:421:0` lane zero in draw 0 it decodes
655071 instead of 130782, a one-cell slip multiplied by the
inverse of the lane's field factor. A single public invertible scalar
can be absorbed by changing the scale in metadata. The doubling test
isolates this native arithmetic path and leaves hardened ciphertext
products and common-scale sums to a different experiment.

Median process CPU was 34.241 and 34.236 ms per four-lane head.
The timed interval covers pair validation and word rounding, two
cross-ring switches, a total of 52 Galois switches, and the final
NTT conversion needed by BGV. Median allocated bytes per transport
were 386,880 on both draws. The B106 lookup, key issuance, trusted
phase checks, decode and the two field continuations were outside
the timer. These are unreserved diagnostics. The first launch
stopped before a receipt because BGV requires NTT inputs even for
scalar addition. The recorded adapter performs the actual NTT
conversions, and preserves the field and fixture contracts.
[Test source](../../experiments/quantized/stories_torus_residue_bridge_test.go)

A direct one-field encrypted handoff is feasible at the observed
output size and sampled transport precision. Its modulus and
available phase margin are insufficient evidence for the signed
wide continuation. The key inventory and the actual Trace residuals
give a bound to improve in a different route. No comparison with
CKKS latency or security is inferred from this component.

```sh
mkdir -p .check/b108-bridge
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b108-bridge/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B108_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B108_RECEIPT=../../.check/b108-bridge/reproduction.json \
  ../../.check/b108-bridge/quantized.test -test.v -test.run '^TestBatch108ResidueBridge')
python3 -m experiments.stories_torus_residue_bridge --require-transport \
  --raw .check/b108-bridge/reproduction.json --binary .check/b108-bridge/quantized.test
python3 -m experiments.stories_torus_residue_bridge --require-transport \
  | diff - benchmarks/batch-108-torus-residue-bridge-replay.json
```
