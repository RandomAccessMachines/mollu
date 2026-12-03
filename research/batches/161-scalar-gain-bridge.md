# Batch 161 · Protected scalar gain and return screen

Frozen 2026-12-03 KST at `7d07bcc` after the full B159 phase
probe and before protected gain evaluation. Use the period-64
aligned source near `2^46`. Retain the exact F40 QK dot and use
real data from the pinned B154 roster. Select the minimum and
maximum gap and the nearest words to real gap −1 and +1 from
all 256 public head jobs. Use the original separate warmup pair.

Use a favorable small source ring of degree 1,024. Issue the
BGV dot under the same uniform binary coefficient secret as
the destination TFHE LWE key. This allows direct extraction
and omits a cross-secret switch. It changes the distribution
from the dense ternary full packet and is unqualified for
production. The measured full packet requires a projected or
switched source key or a separate packed mechanism.

Use rank-one degree-2,048 torus GLWE and the pinned extended
blind-rotation code with 32,768 physical cells at unit stride.
Populate the actual extended accumulator from B158's exact
signed F10 words at integer addresses `i−16384` and add a
quarter turn to the input body. The measured public gain
output is encoded as `round(2^64*word/t_out)`, with
`t_out=3,065,085,953`. Test base `2^11` with four digits and
base `2^8` with six digits, preserving the stock torus noise
parameters from `ParamsUint4`. Both configurations use the
same B158 function and storage, and regenerate their own
blind-rotation keys. Independent draws use fresh key entropy.

For each test sample record the logical input before PBS,
the realized rotation address, the expected coefficient for
that address, and the actual torus output phase. Require
the address to be reachable by B158 rounding after an input
displacement at most `2^-11`. Apply ordinary proportional
modulus switching of the output torus GLWE to the single BGV
`q=2,305,843,009,211,596,801` under the same physical GLWE
secret. Set BGV scale `−q mod t_out`. Check exact native
decoding of coefficient zero against the realized address.
Other coefficients are withheld lookup material. This
small primitive does not pack independent results or release
a downstream ciphertext to the client.

One warmup and four signed samples per gadget determine this
feasibility decision. Record extraction, blind-rotation and
local return diagnostic process CPU, and serialized public
blind-rotation keys. Charge no experimental timing to key
generation or trusted diagnostics. A numerical failure is a
valid diagnostic result. Grade input geometry, return error
and timing separately. Only advance the serial route if both
numeric gates hold and the observed per-sample cost is plausible
against the 241.89 ms packed CKKS control for 256 distinct gaps.
Reject this configured route on a clear mismatch. Different
packed, digit-major and smooth functional bootstraps have
separate cost and precision obligations.
[Extended programmable bootstrap](https://eprint.iacr.org/2023/402) ·
[Modulus switch correction](https://eprint.iacr.org/2026/1533) ·
[Packed functional baseline](https://eprint.iacr.org/2026/367) ·
[Forward aligned phase](159-coefficient-gap-phase.md)

## Outcome

The 1,024-dimensional input was shared across the BGV coefficient
representation and the TFHE key. This avoids the dense-source key
switch a larger pipeline would require. The source phases are
inside the B159 subbudget. Componentwise exponent rounding gave
seven address violations among eight timed observations and three
gain violations at their actual addresses. The two saturated
tails illustrate why the gain and address gates differ. Every
local return missed its exact prescribed F30 word, even when the
input reached a valid lookup cell. The PBS torus residual for the
requested actual-address word reached approximately `4.24e12`
in word64 units. The same-secret proportional BGV decoder agrees
with the logical residue of that noisy output, so the dominant
failure precedes the reverse modulus switch.

Both tested gadgets are rejected. Their median diagnostic CPU
times were 1,581.669 and 2,296.6395 ms per scalar. For comparison,
the complete CKKS path took 241.8895 ms for all 256 gaps and the
projected attention output. The cheapest measured lookup alone uses
over six times that CPU time for one scalar. The scalar experiment
also uses a 268,435,496 B or 402,653,224 B blind-rotation bank.
Expand no serial cohort under this profile. More advanced packed
or corrected functional techniques have distinct evidence.
[Native receipt](../../benchmarks/batch-161-scalar-gain-raw.json) ·
[Independent replay](../reviews/batches-158-163-independent.md)
