# Batch 180 · Compact periodic gain decision

Close the degree-1024 monomial splice and the physical degree-4096 one-polynomial gain with the frozen consumer layout. Coefficient projection into an actual smaller ring is algebraically valid. The degree-4096 candidate fails the modulus screen and its high-prefix gather exceeds the complete B168 key bank. The B168 control covers all 256 protected gaps and the encrypted value projection for 32 query pairs. Its 206.968 ms process-CPU median remains diagnostic. [Frozen specification](180-compact-periodic-spec.md) · [B168 paid control](168-shared-weighted.md)

## Signed support and the compact return

For group `g`, the B163 source has target indices `16j+g`. Before the group shift, an independently chosen query/key feature pair contributes a monomial of degree `8(i+j)+d`, where `-7≤d≤7`. The order-four trace cancels degrees outside `4ℤ`. After taking the `g`-th strand with stride 16, the surviving terms have `d=0` and even `i+j`. The short-ring coordinate is `(i+j)/2`. Termwise signed expansion and a separate exact F40 dot reconstruction give the same support sizes `933, 933, 122`, for `112, 112, 32` targets. No relative monomial shift works for any group pair, across all 1,024 shifts and also on the realized public packet modulo its F40 field. For groups zero and one, even arbitrary coordinate permutations leave at least 21 potentially contaminated targets by cardinality.

For example, shift group two by 365. The desired coordinates of groups zero and two are disjoint. Group two's coefficient zero now lands on group zero's non-target coefficient 365. The intended F40 word `125756761714` becomes `−11674001013046` after adding the nuisance word `−11799757774760`. This is an exact clear signal cross-term from the tracked model operands. Accidental suppression at one coefficient or secret-independent scalar cancellation cannot justify a general monomial splice. [Signed producer](../../experiments/quantized/stories_packed_gain_ingress_test.go) · [Tracked operands](../../benchmarks/batch-154-projection-fixture.json)

The physically shorter return avoids this collision by assigning three distinct classes `Y^(4j+g)` in `Y=X^4`. It keeps all sixteen independent old secret fragments under a new compact target secret. In the notation of B166, `D_b(Y)=Σ_g Y^g(Y^4)^[g<b] a_{(g−b) mod 16}(Y^4)`. Sum `D_b E_b` before centered lowering. Under the declared row phases, the error numerator is `Σ_b D_b η_b − ρ₀ − ρ₁ s_new` and is exactly divisible by `P`. Twelve signed test cases at full-to-compact degree 128-to-32 match literal negacyclic convolution and exact lowering, including 379 nonzero centered error coordinates. No encrypted native result or bitwise backend correspondence is inferred. [B166 projection](166-projected-return.md)

## Carry, gather, and deployment

The old weight-32 lift admits 33 integer translations of each chosen residue. The exact source words `4925030229640` and `4971018511133` are verified from their separately quantized operands. Their true centered sigmoid gains differ by more than `2×9e-5`. The published receipt encloses the difference in `[2046585183114, 2046585183115]/2^52`. At the 66 ordered lifted coordinates, subtract a value strictly between the two acceptance bands. The resulting real polynomial alternates signs and has at least 65 roots, giving depth at least seven in the ordinary arithmetic circuit model. The contract explicitly covers every carry in `[-16,16]`. The replay checks representative reachability at a literal signed H32 extraction coefficient. The recorded encrypted packet does not establish all those carries through the actual producer. Approximate harmonics, digit-aware outputs, and different secret/control contracts have separate obligations. [B173 witnesses](173-guarded-coordinates.md)

Even giving all transforms, packing and the wide product for free, retaining the actual `q0` with seven distinct rescale primes and one `P` requires at least `197.31676` bits at degree 4096. The replay proves the comparison with `2^106` as an exact integer inequality using the eight smallest NTT-compatible primes. With the declared full prefix, the analogous minimum is `292.13932` bits. These minima reject the chosen ordinary Category 128 screening reference. They supply neither a cost for attacking the realized multi-basis transcript nor a lower bound against other normalization, module or scaling schedules. [Security guidelines, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

For the declared schedule, the projected return starts at Q12, CoeffsToSlots consumes three levels, the fused masked merge runs at Q9 and the gain runs from Q8 to Q1. On embedding `Y→X^4`, the canonical 2,048-slot period occurs four times. The 256 logical gains need eight repeats *inside* the compact ring to supply all 32 complex value feature panels in one wide multiply. Free replication is included as an optimistic comparator. The two masked merge maps use the actual bit-reversed real/imag coordinates, and the exact search covers 144 pairs of power-of-two baby-step sizes. It counts distinct directly provisioned Galois material across both maps, with the same Q9 cap.

| Key item | Coefficient B unless specified |
| --- | ---: |
| Already measured B166 input roles, serialized | 3,408,496 |
| Compact projected return, 16 one-row exposures | 14,680,064 |
| Q9 gather, replication granted, 79 keys | 569,507,840 |
| Q9 gather with eight repeats, 84 keys | 605,552,640 |
| Q1 gain return into value ring, modeled native two-row shape | 1,572,864 |
| Q1 value relinearization, modeled native two-row shape | 1,572,864 |
| Q0 wide head fold, three keys | 1,572,864 |
| Complete B168 bank, serialized and measured | 64,493,158 |

The respective minimum-bank BSGS layouts use 134 and 150 rotations across the two inputs. The gather exceeds B168 before charging the compact gain or CtS rotations, traffic, scratch, setup or serialization. The wide return in the table is a paid geometry model with a compatible one-P Q1 basis and a distinct full-degree dense secret. Correct wide gain re-issuance and its joint security would require separate evidence. Switching-key modulus compatibility includes the common Q0/Q1 primes; the B168 value key material itself cannot be reused. Chained rotations can shrink the direct-key union at additional online cost. None of these counts measures the alternate pipeline's latency or deployment residency. [Native DFT indices](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go) · [Results](../../benchmarks/batch-180-compact-periodic-screen.json)

## Reproduction and next gate

Lean checks the real arithmetic depth implication in
`Mollu.LiftedScalarDepth.b180_depth`. Its input is the strictly ordered
list with alternating midpoint residual signs. The exact rational
replay supplies the application witnesses and the lift contract
under which these signs are required. [Frozen theorem](180-compact-periodic-proof.md) ·
[Lean source](../../Mollu/LiftedScalarDepth.lean)

The exact replay ran on macOS ARM64 using CPython 3.12 and the standard library. It reads tracked receipts and source hashes. The small arithmetic checks use seed `570180`. No native or hosted verification run is asserted for this preflight. The independent check archived by Verification agrees on supports, exact residue separation, minimum NTT product and both merge key counts.

```sh
uv run --offline --no-project --python 3.12 python -B -m experiments.compact_periodic_gain_screen |
  diff - benchmarks/batch-180-compact-periodic-screen.json
```

Screen one periodic-state alternative before allocating another large ciphertext. Over an accumulator field, restrict a table to a translation-invariant span of public Fourier characters `χ_f`. A mask coefficient for lane `j` and secret digit `i` acts on frequency `f` by the public scalar `χ_f(a_{ji})`. This is a precise candidate for sharing a protected update while sending only the output gains into the wide value ring. First test whether a low-dimensional span meets the gain bands on the actual guarded address lattice with both signs and margins, and count its encrypted state coordinates and materially shared keys. The same secret does not give a common shift across extracted lanes. An ordinary table with every frequency retained leaves the largest state intact. The gate distinguishes a real reduction in periodic state from repacking independent blind rotations. Field switching and subring encapsulation already supply the compact projection and lifting primitives. Shared-mask bootstrapping supplies a separate batching precedent under its common-mask contract. [GHPS](https://eprint.iacr.org/2012/240) · [HERMES](https://eprint.iacr.org/2023/1244) · [Subring secret encapsulation](https://eprint.iacr.org/2025/1594) · [Sharing the Mask](https://eprint.iacr.org/2025/2112)
