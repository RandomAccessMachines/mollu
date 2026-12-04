# Batch 322 independent review

## Prospective scope

The review starts from `262c7419e4e8e288f3e33782a661741bc2e865fd` and
the frozen comparison at `367662e82a8f816326a35bf234ed31e54790840a`.
Each arm owes the complete encrypted classifier, a separate encrypted
square of the original score contrast, and delivery of ten score integers
and the square on 4,096 logical query positions. Local frame packing and
opening stand in for transport. The release happens inside the trusted
client. Publication of diagnostic plaintext or active-response integrity
is a separate security question. [Frozen protocol](../batches/322-classifier-n8192-live-square-spec.md)

| Prior qualification | Root order | Input log₂Q | Request / scores / square, B |
| --- | ---: | ---: | ---: |
| B316 repeated-row BGV | 16,384 | 152.071869180 | 20,054,048 / 2,560,032 / 949,280 |
| B321 smaller-message BGV | 16,384 | 152.071869180 | 20,054,048 / 2,560,032 / 949,280 |
| B319 sparse CI-CKKS | 32,768 | 213.896582353 | 28,442,656 / 3,993,632 / 1,271,840 |

I decompressed and hashed the three captured qualifications in Python
3.12.12, checked all recorded frame lengths against
`32 + (N/8)*count*(degree+1)*sum(bit_length(q-1))`, and checked the exact
integer products against `2^214`. B316 and B321 used message transforms
of lengths 8,192 and 4,096 respectively with the full ciphertext dimension.
The B319 qualification retained 819,200 projection coefficients in each
draw and had maximum observed complex square error 0.138739720. Their
uncompressed digests are `d4faecd95d5fcf84bf6e313e720681cfd2205e0d0860b798f361b83b29ff5989`,
`85f20e49706ab923cc7ea270874e8f519767156aaab1163ffb0ad3dd25e03321` and
`24fb8c59fccf9ad68445c831608b5a4edc3de53d807b80fbad0f08579d4430e3`, in table order.
[Repeated-row receipt](../../benchmarks/batch-316-bgv-sized-keep-raw.json.gz) ·
[Smaller-message receipt](../../benchmarks/batch-321-bgv-native-sparse-raw.json.gz) ·
[CI receipt](../../benchmarks/batch-319-ci-n8192-native-raw.json.gz)

The fair repeated-row incumbent does the physical row write and the full
native message transforms for each logical request. Inspection of stock
BGV decoding confirms that giving the encoder space for 4,096 outputs
still runs the full ciphertext and field transforms. A separate timing of
8,192 delivered integers would charge duplicate output. CI qualification
requires the live-score checks and retained coefficient comparison as well
as the projected score and square gates. Honest numerical witnesses and
full frame comparisons belong after each timer. The frozen schedule puts
each arm in each block position four times, splits every pairwise relative
order six and six, and balances the six within-block adjacent transitions.
Across-block predecessor transitions are unbalanced and all blocks share
one process and its allocator state. The twelve blocks sample fresh clients
on fixed public fixtures. They cannot estimate population performance on
unseen model inputs. [Native BGV decoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L341-L372) ·
[Full retained projection check](../../experiments/quantized/two_stage_b312_native_h47_test.go)

All arms expose 64 fresh degree-one request ciphertexts per key and use
no public encryption key, evaluation keys or auxiliary basis. The exact Q
products pass the 214-bit ordinary-LWE comparator for nominal ternary
secrets at this rank. The guideline uses Gaussian $\sigma=3.19$ and the
implemented noise is rounded and truncated. The two native rings and
related within-mask coefficient equations also differ from a scalar
ordinary-LWE instance. That screen gives no concrete matched-security
result. No new mathematical identity or general FHE construction is
claimed for the codec comparison. [Security Guidelines §5.1, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12) ·
[Earlier native transcript audit](batch-314-security-source-audit.md)

## Driver review

The dedicated B322 driver reuses the corresponding prepared layer,
contrast and square operations from the three qualified paths. The
repeated arm materializes each logical feature vector once and writes
both native rows during ingress. It opens all three real frames and
uses the full-ring decoder to release the first 4,096 logical values.
The 94,208 duplicate-row validation values are outside the online
sample. B321 charges its embedding and root averaging. The CI arm
checks both live and projected scores and compares all 819,200 retained
score words with the live ciphertext outside the online sample. It
uses the original input, retained-score and square scales and the
same final strict half-unit gate on both fixtures. The code squares
the ciphertext contrast under evaluation before any trusted release.
[Go driver](../../experiments/quantized/two_stage_b322_n8192_live_square_test.go)

The timer includes fresh private key and two codec bindings, input
materialization, actual encryption, all frame serialization and
opening, both layers, the live square and normal output decryption and
integer delivery. Hashing, rechecking exact frame equality, hidden and
contrast decoding, CI live-score and duplicate-row inspections are
after the timer. HMAC tags with an unpublished, random campaign key
check duplicate realized secret material within one campaign. They are
freshness attestations rather than a proof of a distribution. Public
fingerprints cover layer weights, inverse T, frame descriptors and the
smaller BGV codecs' gap, inverse gap and root maps. The frame headers
constrain compatibility and the equality replay checks intact frames.
This boundary collects cumulative heap allocation and GC activity
under the shared prepared process. It measures neither peak RSS nor
physical transfer. [Frame format](../../experiments/quantized/two_stage_transport_test.go)
