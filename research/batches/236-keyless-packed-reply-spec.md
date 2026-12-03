# Batch 236 · Pack the complete two-stage classifier reply

Frozen 2026-12-04 KST from `3e21718` before implementing the
prototype. Keep the trained B046 classifier, all 64 encrypted pixel
columns, 512 queries per frame, both native nonlinear stages, the
original ten output scores and B049's strongest passing BGV,
standard CKKS and real CKKS profiles at degree 4,096. The two
request formats and existing ten-column reply stay callable. No
evaluation key, additional arithmetic level, changed model, or
client nonlinear work enters the candidate.
[B049 full request to release](../decisions/batch-049.md)

## Exact target

At the final one-prime prefix, write the degree-four decryption
phase as `Φ_s(C)=Σ_{j=0}^4 C_j s^j`. For each public multiplier
`u_i` and compatible ciphertext `C_i`, the componentwise sum
`C*=Σ_i u_i C_i` has phase `Σ_i u_i Φ_s(C_i)`. Pack after the
last drop so that neither scale adjustment nor rounding a packed
ciphertext is needed. Keep the dense full-degree secret. The
reader decrypts the packed object before coefficient extraction.
This differs from changing the source secret to lie in a
subring as in ring switching.
[HERMES module basis and ring switching](https://opencryptology.org/2023/1244)

- BGV messages occupy `Z_q[X^8]` in the logical noiseless
  coefficient phase, with the existing scale-one BGV residue
  convention and realized scale after the drop. For at most eight
  columns apply distinct `X^r` with `0≤r<8`. The client gathers
  coefficient indices `8k+r` after native full-size decryption
  and decodes each small ring using the original output scale and
  joint score basis. Error-bearing coefficients outside the ideal
  support can still contribute to every selected column.
- Standard CKKS has four coefficient cosets for width 512.
  Multiplying a second set by `X^2048` puts it into the imaginary
  part of each smaller complex slot. The client extracts four
  coefficient cosets and reads both parts of their complex decode.
  Verify the actual sign convention on an exact publicly formed
  phase before encryption. On occupied pairs require complex error
  at most 0.25 against the intended pair, as well as each separately
  rounded score.
- In real CKKS write `c_j=X^j+X^(-j)` for `j>0` and `c_0=1`
  in the ring fixed by conjugation inside `X^8192+1`. Pack columns
  in the eight public factors `c_0,…,c_7`. A subring component
  `p_r` uses the basis `c_(8k)`. For `1≤r<8`, the packed
  coefficient at `8k+r` is
  `w_r[k]=p_r[k]+p_(8-r)[k+1]`, with all `p_r[512]=0`.
  The residue-zero component is unchanged. Reconstruct in
  decreasing k by exact modular subtraction. Check the recurrence
  against a direct polynomial product and the pinned real-ring
  transforms. The inverse can accumulate off-coset errors, so
  the ideal identity by itself does not admit this CKKS arm.
  [Real CKKS encoding](https://eprint.iacr.org/2018/952)

The eight-plus-two layout needs two degree-four, one-limb replies.
The tight-format forecast is 271,392 B for BGV and 296,992 B for
each CKKS profile, including the 32-byte frame header. The original
64-column tight request is 6,946,848 B. An explicit compatibility
fingerprint distinguishes the new reply layout. Bit identity
through packing and transport concerns the packed ciphertexts
only. The arithmetic output contract concerns released scores.
The recipient is the original input owner and knows the public
classifier. Circuit privacy and parameter security remain
separate questions.

## Native feasibility gate

First use deterministic transparent phases to verify every
recovered coefficient and the standard CKKS imaginary convention.
Then use two fresh symmetric key blocks per profile, the unchanged
extrema, the 512-query pilot and the two archived 512-query
confirmation groups. In each batch evaluate both layers once
on the original encrypted input, then fork its actual same-key
output arrays into the original tight reply and the packed reply.
Check the unchanged hidden states, original and candidate
rounding, all 5,120 opened scores per batch, finite accuracy and
actual serialized bytes. Preserve any failure. Admit a packed
profile only if all its draws pass. Record terminal pack, open
and client-release boundaries. This feasibility run has no
eligible timing claim. In a subsequent timed comparison, give
each CKKS profile its strongest passing reply and keep the
unpacked controls. A projected improvement alone cannot establish
a complete-workload win.
