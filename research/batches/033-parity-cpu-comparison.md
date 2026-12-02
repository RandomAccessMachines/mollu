# Batch 033 compare the packed integer path against CKKS

Freeze the Batch 032 three-drop path and the one-rescale
Batch 026 CKKS control. Both return the same 512 signed
requantized outputs from the same plaintext projection and
receive the same value and parity information. The BGV arm
reads one two-row ciphertext and releases duplicate outputs
in both rows. CKKS reads separate value and parity inputs,
and its released slots round under the frozen 0.25 gate.
Charge all scheme-specific input and output byte sizes.

Prepare inputs, keys and public operands outside the online
span. Time the complete weighted projection from the sealed
inputs, including tag selection, ciphertext products,
rotations, actual rescales, additions, and output production.
Verify outputs immediately outside that span. Serializing
keys and ciphertexts is outside timing. Record their bytes
from the actual objects. Go test wall time is a separate quantity.

Use four independently prepared key blocks on one thread
setting, two warmups per arm, and eight timed evaluations per
arm per block. In each group reverse ABBA on alternate
groups and block parities. Verify all output samples and
report per-block order, median, ratios, and raw monotonic-clock
durations. The pilot clears the latency screen only if
the overall paired median is at least 5% lower for BGV and
all block medians favor BGV. The wire screen compares
input plus output plus the minimal prepared key bank.
Any failure closes this comparison at its observed scope.

Record host activity, worker settings and available compute
coordination. An unreserved run supplies exploratory timing
only. The two schemes share the realized Q/P and sampler but
the joint key-dependent security and downstream-scale costs
remain outside this single-layer comparison. Do not infer a
general model or algorithm win from this layer.
