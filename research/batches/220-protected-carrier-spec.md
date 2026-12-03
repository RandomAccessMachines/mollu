# Batch 220 · Retain the weighting modulus through odd-ring lookup

Freeze 2026-12-04 KST from `afb47ad6c76d02be2902dc33fc2c46e27d402eb4`.
Test whether the same encrypted monomial can supply the high and fine gain
charts for four small fields and survive an actual encrypted F13 multiply
and lowering. The ingress is the undilated B178 protected coefficient
producer using the pinned B154 Q/K request. It computes the same F40
gap integers as the B157 slot producer with different issuance and layout.
Use query 0 at heads 0 and 1 and B132 feature 0 for each head's value
difference. Use one fresh key block without replacement. Freeze separate
checks for the input address, the raw carrier, and the weighted receiver.

## Public contract

Let the logical degree be 16384 and the physical degree be 512. Represent
a polynomial in interleaved strands over `Y=X^32`. Use the B217 fields
193, 257, 449, 577, `q=87961108481`, `P=4503599627763713` and a separate
external-product prime `R=2305843009211662337`. All native masks and errors
use the installed Lattigo v6.2.0 symmetric sampler. Use an H32 target key,
and the full 687 coordinates of the B178 projected binary input key.
Generate two rows over qPR per address coordinate, with phases
`R b + η₀` and `R b s + η₁`. Retain P as a ciphertext limb. The qP
accumulator starts as the public monomial `P X^(−b_addr)`. For each
rounded mask coordinate a, update it with
`C + Ext_b((X^(−a)−1)C)`. Reuse the encrypted result for all eight
readouts. Evaluate the same schedule regardless of the secret address.
A scratch-backed one-digit switch extends each centered qP digit to R
and lowers by R using the native centered rule. Do small exact regression
checks for both signs of the negacyclic wrap and qP midpoint.

Use the exact B201 gain charts at the *realized* rounded address to test
the receiver. Provision public tables for the one nominal address plus
or minus 116 cells in each selected head. This covers the explicit
component rounding support plus sub-cell upstream error on the tested
fixture. Record whether the realized addresses also meet the narrower
archived B201 guard. Moving outside an intended guard is a substantive
failure of that input contract. Keep coarse address displacement and
gain error separate from arithmetic errors. The intended encrypted
carrier phase is `P X^(−u) + η` at the switched u. Check the centered
deviation in every strand. Extract the X⁰ class of a public gain chart
times the carrier, normalize by the field inverse modulo qP, and charge
the resulting filter. The constant coefficient is the selected gain code.

Let `G` be the public integer chart, `D` the constant F13 difference,
and `η_D` its fresh high-basis encryption error. With the stock BGV
tensor scaling t, the t-inverse readout contributes
`(P·G X^(−u) + Gη)(D + tη_D)` to the raw qP phase. Lower the three
components once by P and relinearize under the same realized secret.
Check the exact integer phase at coefficient zero, the centered component
remainders, and each residue before and after relin. Require all 16
weighted outputs to match the integer receiver at the realized address.
Also check full four-field signed CRT for the two selected head terms.
Issue D as a real encrypted input. Do not encrypt the gain or any
intermediate result anew. This checks one head contribution at a time
without the nonlinear Taylor correction, mean, head sum, or B170 successor.
If the phase or field result fails, keep the first divergence and classify
why the downstream comparison is blocked. Address, speed, accuracy and
security each require separate evidence.

## Controls and stop rule

The prepared comparison is B214/B219 and the complete paid CPU
comparison is B168. B201 covers a larger application domain than this
prototype. B218 examines the distinct shared filtered readout model.
Charge ingress key material, qPR selector rows, value operands, P
lowering, final relin, eight filters per address, and an explicit
serial extrapolation for 256 addresses. Record all public sizes outside
trusted diagnostics. Timing from this correctness pilot is diagnostic
and has no matched speed, precision or security interpretation. Stop
at the first result from the one key block and decide whether the serial
module layout warrants a full-packet experiment. A complete successor
requires the missing Taylor, folding and encrypted layout operations.
