# Independent review of Batches 123–127

The review separately reconstructed the selected table and value
coefficients from the versioned fixtures, checked the source and
executable hashes against the measured receipts, and recalculated
the phase arithmetic using integer residues. It reviewed the Go
timing boundaries and Lattigo multiplication source separately
from the arithmetic replay.

| Evidence | Independent check and disposition |
| --- | --- |
| B123 split and field rounding | Reconstructed 120 selected lookup words and all 24 corrected joins. The original split did not preserve the realized nonunit input scale. The initialized path does. Large-field fresh invariant controls already fail, which prevents attributing their failure to transport. |
| B124 projection | Recomputed 1,152 exact selected field phases from the common and separate raises. Full-polynomial pass counts are those emitted by the trusted Go evaluator. Terminal success and native product failure are separate observations. |
| B125 theorem | The exact read at message one forces `p∣d` by primality and `d∣p*u` by coprimality. The product of distinct primes then divides the denominator. A witnessed nonzero read is necessary for the absolute inequality. The theorem gives no universal bound for approximate or multi-lane codes and no failure probability. |
| B126 multiplication | Replayed 768 selected native tensor differences and the common-field reads, with relinearization residual at most 3,855 raw `Q` words on the recorded coordinates. The measured term cannot fix the ordinary product failures at those coordinates. Public scaling and prepared RGSW share the wider bundle's failure. The ideal raw common scalar produces the same rounded integers at all 192 checked selected points. Per-coefficient native multiplication checks in the Go run and this independent sampled replay are distinct evidence. |
| B127 eight-head fold | Reconstructed all 384 selected coefficient words and 384 weighted head words per arm, and the 48 final expected residues. Summing the measured signed absolute head phases around the correct ideal integers reproduces both p257 failures. The mean contributes below `2.1e-11` decoder cells in those two witnesses. All sampled clear integer outputs exceed the centered range at modulus 29,041. |

The B127 preparation code issues 32 native RGSWs, eight
short ciphertexts and two field means, for 17,086,588 bytes.
The paired paths reuse those prepared objects. Three evaluated
packets start with each arm. Both paths consume the same
prepared external-product operations. The bundled arm saves
rotations and ring raises. Protocol gates include exact final
residues, so rejected timings carry no speedup claim for a
correct fold. Reusable serialized bytes do not measure resident
heap or process RSS.

The BGV invariant path performs a scaled extended tensor and
rounding in addition to relinearization. The B124 receipts do
not separate their realized error contributions. Future analysis
must preserve the distinction between rounding in the actual
native representations and exact multiplication of ideal phases.

The security scope includes the related short-to-source-ring
rotation key, the switch from the embedded source secret to the
independent target secret, and encrypted gap/value operands
under that shared target across fields. Trace and relinearization
keys are published only by the arms with those dependencies.
No joint attack analysis here establishes security equivalence
with CKKS. Ring switching, CRT and prepared external products
are established ingredients. The new evidence is the passing
prepared component and the quantified phase-budget limit in
its particular value continuation.

[Frozen proof](../batches/125-linear-bundle-targets.md) ·
[B126 replay](../../benchmarks/batch-126-field-operators-replay.json) ·
[B127 replay](../../benchmarks/batch-127-prepared-field-value-replay.json) ·
[CHIMERA](https://eprint.iacr.org/2018/758) · [HERMES](https://eprint.iacr.org/2023/1244)
