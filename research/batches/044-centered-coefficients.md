# Batch 044 test signed lifts and uniform terminal precision

Freeze 2026-12-03 KST after the Batch 043 one-prime BGV failures.
Keep the trained model, `N=4096`, stride 5, and all ten released
integer scores. The coefficient backend already matches the
stock tensor arithmetic bit for bit. Ordinary BGV's stock
coefficient encoder maps a negative word `-v` to `T-v` before
embedding into Q. Congruence modulo T preserves the ideal
message. The representative changes the size of the multiplier
that acts on the error in Q. The proposed encoder lifts signed
coefficients directly into each Q limb, multiplies by `T^-1`,
and converts to NTT form. This applies to public masks, the
centered bias and the requester polynomial. The evaluator and
selected-coordinate decoder are unchanged.

## Isolate the mechanism

Use the original basis at T=65,537 and N=4,096. For each screened
single-prime shape use the same canonical requester ciphertext
and compare canonical public coefficients with centered ones.
Decode both through the stock integer decoder. Record one
physically lifted public coefficient and the two raw results.
Separately run the centered requester encoding and verify its
realized fresh errors against the encoded polynomial. Extension
of a guarantee from the centered path to the stock requester
would require accounting for the extra positive unit on each
negative coefficient.

## Uniform precision hypothesis

At the fixed geometry use the Batch 041 joint basis and T=40,961
for the BGV candidate. This basis preserves the model and
omitted edge. Center every transmitted coordinate using its
certified range and recover the tenth score exactly at the
requester. Use the original basis for the CKKS control to
avoid amplifying its final-coordinate error. Both use ordinary
symmetric RLWE, matching secret and error laws, no P basis, no
gadget material and the same factored NTT evaluator.

Assume the realized fresh phase error polynomial `e` has each
integer coefficient in `[-19,19]`. Import the sampler and exact
encoding correspondence separately. For a centered word polynomial
`F`, the BGV phase multiplied by T has the following integer
representative at each target before centering modulo Q.

    ideal + T [(L+2EF)e] + T^2 [E e^2]

For the coefficient CKKS schedule with input scale D, the
corresponding expression divided by D squared is

    ideal + [(L+2EF)e]/D + [E e^2]/D^2.

Use exact public coefficient norm bounds on the first term. To
bound the second, `E*` reverses the Laurent exponents in the
same negacyclic ring. The norm of multiplication by `E` in
the unitary coefficient FFT is its largest root magnitude.
`ceil(||(E E*)^2||_1^(1/4))` bounds this magnitude using only
integer arithmetic. A selected coefficient of `E e^2` can
be written as an inner product of `e` with the corresponding
signed reversal of `E e`. Thus its absolute value is at most
that magnitude times `N * 19^2`. If the full BGV expression
stays inside the Q half interval, reduction modulo T returns
the exact score residue. CKKS must stay in its Q half interval
and within 0.25 raw-score units throughout the same support.

Compute the complete bounds before timing and check all strict
inequalities against the exact realized primes. Use the first
passing BGV prime request from 59 and 60 bits. For a CKKS
control use the smallest dyadic scale certified by this norm
model and a balanced two-prime profile with enough product Q.
Exercise an explicit admissible coefficient error witness at
the largest usable dyadic scale on the 60-bit one-prime CKKS
shape. Keep that counterexample scoped to the named geometry
and uniform contract. Preserve the passing one-prime CKKS
sampled run from Batch 043 as a separate control.

## Deployment comparison

After phase and correctness checks, compare these two certified
parameter choices in four independently keyed ABBA blocks and
eight disjoint held-out images per arm per block. Keep one
extremal warmup per key block. Charge the signed requester
layout, encode, encryption, common NTT arithmetic, decryption,
score recovery and the entire serialized input and output.
Take separate process CPU and allocation readings for the sample
loop. Replay observations of the profile failures independently
from the timing decision. Report eligible timing only with a
host reservation and the declared observation checks. Otherwise
keep the serial comparison diagnostic.

The experiment concerns one terminal quadratic classifier. Both
reports disclose the quotient-ring output and decryptor's access
to its unused coefficients. Later nonlinear evaluation and a
private model are outside this interface. The conditional norm
certificate is an exact artifact. It is separate from a universal
proof of the Go backend or concrete security across Q profiles.

The first completed diagnostic used stock coefficient decoding.
The two-limb CKKS path reconstructs every coefficient as a big
integer even though each output group uses only five. Retain that
receipt for attribution. Before the second measurement, give both
schemes a shared selected-coordinate decoder. It does a complete
inverse NTT but reconstructs only the first five coefficients of
each group. Center each exact CRT integer before decoding. Charge
nearest-integer release and joint-coordinate recovery inside this
version of the complete phase. Keep the ABBA inputs, key policy
and output bytes unchanged and check stock correspondence outside
the timer. Also run a separately labeled one-limb Q56 control for
both schemes using the original basis and a sampled accuracy gate.
Use the centered BGV lift in that control. It answers whether the
storage or timing advantage persists at equal ciphertext width
when the requested precision policy is based on sampled inputs.
