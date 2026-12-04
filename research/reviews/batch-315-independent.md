# Batch 315 independent review

The B309 basis and plaintext field instantiate at standard N8192,
but the unchanged retained modulus fails the live square on all
three fresh masked draws. The transparent draw passed. Hidden values,
original scores and the restored contrast are exact in all four
draws. Independent integer and field replay isolates the first
failure to centering the degree-eight square at the retained modulus.

## Ring and workload

I reviewed freeze `075e7d8` and compiled source
`48a5378fe836666dbf7315a16f09b111d3a00144`. The four actual Q primes
and T are prime, distinct and each 1 modulo 16384. Lattigo's explicit
standard ring uses native order 2N, realized here as 16384. A
generated-prime convention can impose a higher divisibility grid.
The existing Q0, the 33538049 divisor and T fail the 32768 grid.
The message ring is fully split at N8192 because
`147457−1 = 9*16384`. Its recorded root 94083 has order 16384.
The explicit ring construction and the actual message-ring dimension
agree with the standard-order case in B314.

The program copies the same ordered 4,096 queries into both physical
rows. The two root rows are powers of five and their negatives in the
root exponents, so the repeated plaintext vector is inversion-invariant.
The encrypted request still has 64 degree-one columns and the full
8192-coefficient shape. All delivered values in both physical halves
are checked. The experiment processes 4,096 independent queries per
request, with three fresh masked requests plus one zero-mask control.

The old divisors are removed in the same order and the contrast and
square tags remain 118303 and 13568. The original scores use the
same-tag Q0 projection and ten degree-four outputs. The contrast
restores the original two joint centers before the degree-eight
ordinary square. The retained output and score copy are separately
framed and opened. The actual widths and packet counts are

| Frame | Bytes |
|---|---:|
| 64 inputs across four limbs | 19,398,688 |
| Ten Q0 original scores | 2,560,032 |
| One retained two-limb square | 903,200 |
| Total | **22,861,920** |

These use widths 50+48+25+25 with 32 header bytes per frame. The
same physical reply contract doubles coefficient payload relative
to B309 while keeping the number of distinct queries fixed.

## Independent failure replay

I regenerated the ordered B301 and B303 targets from the pinned
model, duplicated both root rows, and independently decoded the
recorded restored phase at all slots. I computed the exact integer
square by modular negacyclic transforms and CRT, using the absolute
coefficient bound for uniqueness. A third test-only verification
prime was sufficient on each masked draw. Short direct signed sums
matched selected coefficients. This method is separate from the
archive replay's integer multiplication. All 32,768 reconstructed
square coefficients match the native output after exact centering.

| Draw | Unreduced square coefficient peak | Off-coset wraps | Wrong field slots | Wrong integer squares |
|---|---:|---:|---:|---:|
| Transparent mixed | 95312468871225 | 0 | 0 | 0 |
| Masked synthetic | 306892320677434543059991714782 | 2,206 | 8,192 | 8,192 |
| Masked mixed 0 | 335886606166375040206607123904 | 1,945 | 8,191 | 8,191 |
| Masked mixed 1 | 164747626567358415003000433540 | 102 | 8,192 | 8,192 |

Every nonzero wrap is off-coset modulo T. The field and canonical
root digests match the independently decoded outputs. With the
actual product Q coprime to T, the coefficient quotient is harmless
exactly when it is divisible by T. In the synthetic draw, the first
coefficient is `−197546041570431630900446062875` before centering
and `21693652122139754171919423206` afterward. The quotient is −1,
nonzero modulo T. Slot zero has margin −1035 and expected field
square 39026. Its observed field word is 18633. The slot counts
differ from the coefficient counts because field decoding mixes
coefficients. This establishes a headroom failure on the sampled
profile with a correct modular tensor.

The unchanged retained radius is
`109619846846285692536182743040`. Applying B308's factor-eight
size rule to these observed products gives a lower keep-prime
threshold of 4773235761082085. I independently excluded the two
earlier aligned candidates and certified 4773235761119233.
The resulting 53-bit keep models 23,563,360 total bytes. This is
a conditional capacity forecast on the old observed phases. A
new basis and new masks need their own native precision gate.

## Security scope and reproduction

The exact full Q product is about 147.456 bits. It is above the
ordinary 106-bit N4096 guideline ceiling and below the 214-bit
N8192 entry discussed in B314. This comparison is a modulus-category
screen. It does not establish the attack cost of the realized
ring-sample transcript or supply matched security with CI.
The masked samples retain the same iid ternary and bounded Gaussian
descriptions and an empty evaluation-key bank. There is no eligible
timing measurement at the new ring size.

```sh
python3.12 -B -S -m experiments.replay_b315_bgv_ring_lift --verify
```

The canonical replay passed with the recorded local binary supplied.
Uncompressed native SHA-256 is
`e7f86948e0aa3560e3698440247cb2107391ed1f855445ac06506a44e73b84e4`.
The archived Go 1.25.2 Darwin arm64 test completed the diagnostic
and the numerical qualification is false. This review ran an
independent full phase and field replay without collecting fresh
keys or timings.

[B315 frozen spec](../batches/315-bgv-ring-lift-spec.md) ·
[Native receipt](../../benchmarks/batch-315-bgv-ring-lift-raw.json.gz) ·
[B314 table-screen scope](../batches/314-security-fairness-spec.md) ·
[Published ceiling transcription](batch-022-exposure-correction.md)
