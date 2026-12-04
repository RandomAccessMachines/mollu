# Batch 301 · Full-occupancy BGV passes the two-stage transparent screen

On one public plan with all 4,096 message slots occupied, the
unchanged early-drop BGV classifier recovers all 40,960 hidden
values and all 40,960 original scores in the zero-mask model.
Both drops preserve their actual quotient equations without
centered wraps. This advances the full-occupancy geometry to
a native mask check. It gives no latency or encrypted
precision result.
[Frozen protocol](301-full-occupancy-bgv-spec.md) ·
[Exact receipt](../../benchmarks/batch-301-full-occupancy-bgv.json)

## What the full-row model checks

B243 and B256 encode each request in a degree-512 message
subring of a degree-4,096 ciphertext. Evaluation at each
ambient root restricts to one of the 512 small roots.
The direct subring check finds eight repeated copies of
each small coordinate. Since T = 147457 splits the full
message ring, the candidate instead assigns a distinct
query coordinate to every ambient slot. This is established
CRT SIMD batching under one client key, and the model
does not move a learned map to the client.
[Smart–Vercauteren SIMD](https://eprint.iacr.org/2011/133) ·
[Existing sparse codec and client ownership](242-fresh-client-plan-spec.md)

The checker authenticates the actual B046 model and joint
head and the archived B047 pixel features. It independently
computes the first centered hidden layer from all 64
quantized features and the squared neighboring differences.
It evaluates both the original second-layer score formula
and the joint head. Agreement after undoing the joint
centers and sum coordinate restores all ten original
scores. The ordered checks reproduce the archived hidden
and score hashes for 1,024 confirmation and 512 pilot rows.
The other 2,560 queries are fixed synthetic symbol vectors
for occupancy and range stress.
[Trained model](../../benchmarks/batch-046-learned-two-stage-model.json) ·
[Joint score basis](../../benchmarks/batch-046-joint-output-basis.json) ·
[Archived inputs](../../benchmarks/batch-047-columns-fixture.json)

An exact NTT uses the logical BGV positive and negative
power-of-five roots. A different primitive plaintext root
only permutes signed coefficients in this exact polynomial
model. The independent small-ring signed convolution agrees
with the exact balanced product. The full integer polynomial
pipeline performs both quadratics and applies the physical
phase quotient with the same Q chain and scale tags. For
the transparent body, define U = T·phase and
ρ = center(T⁻¹ U mod d). The ordinary d drop yields
(U−Tρ)/d with the retained centered basis, and the functional
scale tag is divided by d in F_T. All 81,920 coefficients
satisfy exact integrality; neither drop wraps.

| Maximum absolute centered physical phase | First drop | Final drop |
|---|---:|---:|
| Before divide | 4,593,330,919,434 | 5,487,332,809,808 |
| After divide | 177,462 | 193,912 |

All hidden, joint and original decoded values agree exactly
for both groups. The actual trained archived joint score
matrix has rank ten over T. A common fixed linear class
decoder cannot recover that matrix from fewer than ten
class planes. This rank result leaves ciphertext packing
that changes slots, richer decoders and other output
contracts open. The evaluated zero-mask representative
sets all nonconstant ciphertext components to zero.
The native mask, secret powers and remainder phases need
the separate test.
[Exact phase model](../../experiments/stories_b301_full_occupancy_bgv.py) ·
[Existing B240 native drop audit](240-bgv-early-drop.md)

## Complete packet model

Every row provides 4,096 queries to one already loaded
model and one requester. Packet counts use the archived
32-byte header, tight prime-bit limb widths, 64 degree-one
input columns and degree-four replies. Full occupancy
removes the lane space used by the sparse two-reply codec.
Dense ordinary BGV sends ten replies and uses no
evaluation-key bank. Sparse rows repeat the archived
transaction under the same requester with setup removed.

| Execution boundary | Request + reply ciphertexts | Modeled tight bytes |
|---|---:|---:|
| Eight sparse early-BGV requests | 512 + 16 | 54,477,312 |
| One dense early-BGV request | 64 + 10 | 7,833,664 |
| Eight sparse standard CKKS requests | 512 + 16 | 57,950,720 |
| Two dense ordinary-real standard CKKS requests with unpacked replies | 128 + 20 | 16,863,360 |
| One dense CI-CKKS or ideal dual-lane standard request | 64 + 10 | 8,431,680 |

The large gain over sparse transactions is an occupancy
benefit. Pairing the ten real score planes into five
complex replies per ordinary CKKS request would reduce
that two-request model to 15,378,560 bytes. Its packed
release needs a separate accuracy check. At equal
occupancy the BGV candidate uses 598,016
fewer modeled bytes than the projected CKKS geometry
with the archived widths, about 7.09%. The dual-lane row
grants the shared square without charging any Galois key
or conversion. This is a favorable price for that
particular degree/width layout. Further repricing,
relinearization or a different reply geometry requires
its own matched contract. Dense CI and complex dual-lane
accuracy have not been shown for this workload. The row
does not rank actual performance or prove matched security.
[Measured preloaded control](243-fresh-client-transaction.md) ·
[Cold BGV specialization](256-outer-rlwe-cold.md) ·
[CI-CKKS](https://eprint.iacr.org/2018/952) ·
[DuetFHE shared square](https://arxiv.org/html/2611.29350v2#S3.SS1)

The first and second nonlinear stages require 24 and
ten distinct squares per packet. Under the archived
ordinary degree-one and degree-two tensor kernels, this
gives 336 unique polynomial products counted per active
RNS limb before the separately charged linear parts.
Eight unmerged sparse BGV packets repeat that server
circuit eight times. The denser client codec has larger
message transforms per ciphertext. Setup, encode,
encryption, release, and memory still need native data.

## Reproduction and decision

Python 3.12.12 on macOS arm64 ran the exact model under
cooperative CPU lease `275970de-40b2-462c-ba8a-c717878f75a0`.
No native build, key or encrypted output was produced.
The new evidence concerns the existing classifier
complete arithmetic path, with no private Transformer
throughput or new-scheme claim.

```sh
python3.12 -B -m experiments.stories_b301_full_occupancy_bgv --verify
```

Next run the same 4,096 queries with fresh native masks
and check the physical phase through both drops and the
ten dense replies. Qualify the strongest same-capacity
CI-CKKS control at its actual hidden and score gates.
The multi-query improvement requires one requester with
these queries available together. Independent client
secrets and additional waiting time remain outside it.
