# Batch 188 · The guarded chart can absorb the final comparison

The refitted B184 chart accepts half-up rounding of the
unwrapped phase by 15,360. It removes the final
quotient-dependent comparison from the finite contract.
The chart still owes a protected quotient or a different
protected initializer. An exact scalar implementation
with the declared ordinary BGV schedule exceeds the B168
budget. [Frozen protocol](188-protected-quotient-spec.md) ·
[Exact receipt](../../benchmarks/batch-188-protected-quotient.json)

## Relaxed address and weighted output

Write the actual phase as `R = r + kq'`, with `r`
centered and `|R| ≤ 115(q'−1)`. Then

```text
floor((R + 7680)/15360) = k·131072 + floor((r + k + 7680)/15360).
```

The integer lift perturbs the pre-round canonical residue
by at most 115 units. The possible rounded cells depend on
the original phase interval. Exhausting the 2,027,520
centered residues for all 264 tracked lanes and every
resulting lift-dependent address interval adds only five
head/cells, from 391 to 396. This refines the earlier
whole-cell slack test. For pair `(346,62)`, head 5,
`r=75486747,k=−115` takes exact address 4915 to relaxed
address 4914. The unchanged chart reads F30 code
`−1643462903613` there, and its lower error bound is
already beyond the gate. The unchanged chart fails all
five added cells.

Intersect the accepted F62 bands per signed cell, select
one compatible F30 code, then refit the eight centered
Laurent polynomials. Maximum absolute exponent is 55.
The same balanced readout still has depth six. The replay
checks all 396 head/cells and all 2,112 weighted
features, including warmup. Maximum gain error is at
most `5.446964e-5`. Worst feature error stays
`2.979315704649e-4` under the `5e-4` gate. Each
feature bound permits independent choices from each
head's actual guarded addresses. This is exact finite
clear correspondence at the pinned weights and phase
envelopes. Protected preparation, refresh behavior and
generalization to other inputs remain untested.

## What the quotient costs

Using `R=15360A+B`, the relaxed address is
`A+floor((B+7680)/15360)`. The folded divisor
formula accepts the half-shifted dividend using just
three high radix-16 digits and a 10-bit remainder.
Its largest high word is 3,457 and its digit sum is
at most 42. The oracle checks 6,916 suffix endpoints.
Within a high word the quotient stays fixed and the
remainder increments with its low bits. The two
thresholds correct ordinary division by 15 once the
digits are available. The final remainder can be
omitted for the relaxed chart. Protected digit access
still has to be paid. Lean proves the high-word
quotient identity under the explicit digit-sum bound.
[Lean](../../Mollu/AddressCharacter.lean)

An exploratory relaxation rounds the public terms to a
multiple of `u`, adding at most `115u` q-grid units in the
worst case over all selected terms. It requires the
rounded residue plus lift to lie on the `u` lattice. At
`u=16` the reduced divisor is 960 and the maximum
shifted dividend is 221,050. The resulting 461 cells
retain the same weighted error bound at depth six with
maximum exponent 61. At `u=32` the sufficient envelope
already aliases head-two cell 264 with a separation of
49,200,413,965,805 F62 codes between the bands. This is
an envelope failure with public arithmetic, with no
inference about the actual sampled encrypted failures.

Dropping the small carry gives a distinct failure. The
same public body 4,049,223 and two mask terms 15,359
and 1,053 in separate blocks admit equal A=263 when
neither or both are selected. The resulting phases
4,049,223 and 4,065,635 are allowed under the two
real head-two guard intervals. They demand different
relaxed addresses, 264 and 265, with disjoint gain bands.
A readout that receives only A and the public mask
cannot distinguish this pair. The witness allows
separate legal secrets and does not assert that both
occur under one key.

An exact direct scalar character remains expensive
even with the comparator removed. For a single legal
fixed public mask on the structural domain, use body
zero. The first seven one-of-three blocks contribute
one of `0,4^j,2·4^j,3·4^j`. The remaining 222
contribute zero or 15,359. All terms have quotient
zero. The overlapping intervals make every B from
0 through 3,426,081 reachable. Both character
interfaces require `P(B+15360)=ζP(B)` over
3,410,722 distinct B values. The leading coefficient
of `P(X+15360)−ζP(X)` is `(1−ζ)lc(P)`, so
the polynomial is nonzero and has the same degree.
Lean proves the generic root-count inequality for
the scalar circuit model. The constructed instance
therefore requires multiplicative depth at least 22.
The witness is a structural mask and secret-choice
envelope. It is independent of the realized mask
distribution in the archived encrypted packets.

A separate actual lane gives a depth-13 floor for
the exact character. Pair `(379,327)`, head 2,
admits an interval with 7,638 consecutive residues
at address 3819 and 42 at 3818. Fix its first
residue as the public body and use the first seven
blocks above to span the interval. The quotient sum
A stays fixed. The larger plateau supplies 7,638
roots of the difference from its constant character,
with a distinct value on the smaller plateau.
This only concerns exact character output. A
gain circuit with a different representation can
identify adjacent addresses when the value
contract permits it.

At degree 16,384, the deliberately favorable
ordinary one-P singleton control waives the terminal
rescale and rescales before its first relinearization.
It still needs level 20 at that relinearization,
or 121,110,528 coefficient bytes. Adding the measured
B178 ingress gives 125,044,464 B, before the chart or
value return. Degree 32,768 costs more. At degree 4,096
and 8,192 the same model's minimum QP bit lengths
exceed the ordinary screening reference. An alternative
with bit planes, lazy secret powers, seeded storage, a
direct gain readout or a different modular representation
is outside this price argument. No new basis, encrypted
precision, joint security or timing result follows.

## Reproduce

The exact work consumed the pinned B132, B154, B166,
B178, B184 and B187 receipts on macOS ARM64 with
CPython 3.12.10. Independent verification re-derived
the lift envelope, fitted the five extra cells and
recomputed the bound and key price.

```sh
python3 -B -m experiments.protected_quotient_screen |
  diff - benchmarks/batch-188-protected-quotient.json
lake env lean Mollu/AddressCharacter.lean
```

Use the no-comparator chart for the next initializer
screen. Require a paid radix or direct gain mechanism
with lower cap before funding another full encrypted
run. [Decision and independent evidence](../decisions/batches-188-189.md)
