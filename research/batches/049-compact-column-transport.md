# Batch 049 charge compact transport on both inference paths

Frozen on 2026-12-03 KST at Batch 048 local head
`bd62dd5`. Keep the same 512-query groups, pretrained integer
classifier, extrema warmups, sparse codecs, exact parameter
chains, two nonlinear stages, and release gate. Use the native
half-degree BGV, standard CKKS, and real CKKS configurations that
passed Batch 048. The server receives only ciphertexts and the
same public arithmetic as before. No evaluation keys are issued.

Each scheme uses the same fixed transport contract. A request
has 64 degree-one ciphertexts. A reply has ten degree-four
ciphertexts. Their sizes, role, exact ordered Q, active prefix,
ordinary NTT representation, and numerical metadata bind to the
public parameter plan. The decoder reconstructs the same
ciphertext arrays and exact metadata from that public plan. A
32-byte plan fingerprint distinguishes format, role, ring
and dtype, model, size, and metadata. It identifies the negotiated
shape. Transport authentication is outside the benchmark.

Test both formats before drawing any cost conclusion.

| Format | Payload |
| --- | --- |
| Compact words | Greedy consecutive low-bit limb grouping into 64-bit words. The CKKS 23- and 25-bit request limbs share a word. Both request schemes use two words per coefficient. |
| Tight bits | Each limb has its exact unsigned canonical bit width. Pack its coefficients consecutively across little-endian 64-bit word boundaries. All tested limb blocks end on a word boundary. |

Every encoded coefficient must be canonical below its active
prime. Decode checks the exact frame length, header, cell bounds,
and any unused high bits. The level, scale, and dimensions must
match before encoding. Test altered and truncated frames.
Pin a bitwise ciphertext round trip at both boundaries and
check original vs transported output on the same encryption.
Source and recovered arrays require independent backing storage.

The compact-word request plus reply forecasts 10,027,072 bytes
for every arm. Tight packing forecasts 8,303,680 bytes for BGV
and 8,431,680 for either CKKS arm, including two 32-byte headers.
Each tight request carries 106 bits per coefficient across two
components and 64 ciphertexts. The final limb costs 53 or 58
bits. The predicted tight-wire difference is 128,000 bytes.
Use actual emitted lengths to determine the result.

## Frozen arithmetic target

Let `R` be the power of two for the start bit of a field
in the current word, `M` the machine radix `2^64`, and
`D` the positive radix of the field. State the following
for natural numbers, abstracting the word radices. If
`0<R`, `0<M`, `0<D`, `R ∣ M`, `a<R`, and `v<D`,
set `x=a+R*(v+D*tail)`. Then
`((x % M)/R + (M/R)*(x/M)) % D = v`.
It covers the contribution of the following word at a
straddling field and removes arbitrary trailing bits.
This proves arithmetic in the stated model. Check Go's
shifts, bit counts, word boundaries and representative guards
on real arrays.

For the finite next-word read, retain the original statement
and add one explicit hypothesis `D ∣ (M/R)*M`. Under that
hypothesis, replacing `x/M` in the extracted field by
`(x/M) % M` still gives `v`. For the stated machine and
field widths this divisibility follows from the powers of two.

## Frozen comparison

Run six independent key blocks, each with the two fixed 512-query
validation groups after an extrema warmup. Use the arm order
BGV words, standard words, real words, BGV tight, standard tight,
real tight. Use a six-treatment Williams design. The first block
visits indices 0, 1, 5, 2, 4, 3 and block k adds k modulo six.
Match the input group and block index across schemes, and sample
fresh independent symmetric keys and encryption for each arm.
Keep the prior numerical gates. A failed required observation
disqualifies that arm. Execute a single specified campaign and
retain any failures.

Use one serial CPU worker with prepared code, GOMAXPROCS=1 and
GOGC=100. Setup covers the public codec and frame preparation.
Complete time includes input quantization and encryption,
both pack and unpack directions, both server stages,
and client decryption and release. Record allocation and process
CPU separately. The in-process frame represents the wire bytes.
Wall time over an actual network is outside this interval.
Unless a compatible reserved host campaign is established, label
the paired time diagnostic.

Compare BGV words with both CKKS words, BGV tight with both CKKS
tight, and BGV tight with both CKKS words. Use the same practical
criterion as Batch 048. The paired median must improve at least
5% with every key-block median lower, and the response-plus-request
bytes must decrease for a joint win. A same-format CPU win tied
on bytes remains useful. Assess the different formats on their
time and wire tradeoff without weakening either numerical gate.

Word-sized composite NTT and ordinary bit-packing are established
techniques. This comparison confines the change to network
representation so the full cost of the stronger CKKS control can
be measured separately from changing its arithmetic.
[Grafting Appendix A.2.1](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=16) ·
[SEAL serialization example](https://github.com/microsoft/SEAL/blob/61cc4c779e4fac2ef13f8d3daab716298d345e2e/native/examples/7_serialization.cpp)
