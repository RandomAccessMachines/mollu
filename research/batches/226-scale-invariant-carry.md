# Batch 226 · Scale-and-round leaves insufficient weighting headroom

The native BFV-style scale-invariant tensor recovers the remainder
on the same paid taps where ordinary BGV composition fails. The
fused quotient with retained modular scale still wraps on the next
encrypted value product. Both ordinary and scale-invariant final
tensoring fail on this source. The fresh canonical chart and
prepared remainder controls both give the intended residue. Close
this two-tap profile. [Frozen protocol](226-scale-invariant-carry-spec.md) ·
[Raw](../../benchmarks/batch-226-scale-invariant-native.json)

## Exact scale and phase accounting

Compose `r=σ(ℓ₀−16)+16` using the two realized tap ciphertexts.
For the invariant tensor Lattigo lifts the centered input words,
forms three integer polynomials and rounded-divides each by q in
its public multiplication basis. The native output then multiplies
by t. For t-scaled chosen input phases U and W, write the integer
component lifts' t-scaled phases as `U+q I` and `W+q L`.
With ρ the degree-two phase of the centered component remainders,
the selected decoder argument before relin is

```text
(U W − t²ρ)/q + U L + I W   (mod q).
```

The oracle checks all three rounded components against integer
convolution and verifies the raw divisible numerator and the
resulted phase. The q multiple `q I L` does not affect the
authorized residue. The resulting invariant scale is
`d=(-q)^(-1) mod t`. At t=193 it is 21. The coefficient-domain
fused gain uses `d·(64 A+t⁻¹(V+32))−R` with honest tag
`64d mod t=186`. No physical multiplication of the dense
remainder by centered inverse 64 is needed. The ordinary and
invariant weighted outputs retain tags 186 and 46, respectively.
[B225 receiver law](225-early-carry.md) · [Pinned invariant tensor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

## One actual guarded comparison at field 193

The corrected native draw reached actual address 5,771 with
carry 2 and remainder 33. Both arms share the realized 512-word
signed rotor and the two paid traces on the same nine-key bank.
The invariant method has one t-scaled remainder argument peak
of 311,485,595, against 44,228,090,337 for ordinary composition.
It changes the remainder outcome from one wrong coefficient
after wrap to all 512 correct. All entries below are chosen
integer arguments and actual decoded coefficients at index zero.

| Stage | Expected field residue | Ordinary remainder path | Invariant remainder path |
| --- | ---: | ---: | ---: |
| Remainder | 33 | 180 | 33 |
| Retained chart gain | 107 | 162 | 107 |
| Ordinary native value product | 58 | 80 | 29 |
| Invariant native value product | 58 | 91 | 67 |

The selected pre-centering arguments of the two final invariant
remainder paths are 1,534,098,807,006 and 775,552,005,548. Their
residues before q centering are correct. Centering shifts the
chosen arguments by 17 and nine q turns. Both final products
with a fresh prepared low-noise remainder pass on that same
realized value input. These facts distinguish a late precision
failure from mismatched chart or plaintext scale semantics. The
public quotient fusion uses two forward transforms. In the paid
prototype the original tap oracle and the fused receiver read
the P limb separately. Any later use of shared scratch must
account for what it saves. The 71,738,256 B realized evaluation
bank matches the serial B223 geometry. Public BFV multiplication
adds no key family. There is no eligible pipeline comparison.
[B168 complete baseline](168-shared-weighted.md) ·
[Independent replay](../reviews/batch-226-independent.md)

## Retained unsuccessful gates

The first field-193 driver used a generic RLWE real-valued
metadata scale of one. Pinned `Scale.Div` then recorded a real
quotient instead of the required odd-field quotient, and the run
stopped before the numerical candidate gate. The corrected
driver attaches the field modulus to the same physical scale
one. Its single replacement field-193 draw completes and
rejects the weighted algorithm. Field 1,249 fails the P/6 guard
at actual raw phase error −2,075,185,192,888,591. That field has
no replacement draw and the failure is a guard rejection.
[Original scale defect](../../benchmarks/batch-226-scale-metadata-failure.json) ·
[Field 1249 guard](../../benchmarks/batch-226-outside-carry-guard.json)

The typed build is `6ee3add445e6aeb203f3a3798fbb0ac07e48d11c`
on Apple M1 Max macOS ARM64, Go 1.25.2 and Lattigo 6.2.0.
The recorded typed-scale run is the only numerical field-193
comparison. Continue with the actual direct signed carry from
B227 as the positive receiver. Neither serial rotor has the
complete B168 key or workload budget.
[B227](227-native-direct-carry.md)

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
python3.12 tools/research_resources.py run --owner mollu-b226-typed-scale --kind experiment \
  --cpu 2 --ram-mib 4096 --scratch-mib 512 --wait-seconds 90 -- \
  env GOMAXPROCS=2 GOMEMLIMIT=2500MiB GOGC=100 MOLLU_B226_FIELD=193 \
  MOLLU_B226_FIXTURE="$out/fixture.json" \
  MOLLU_B226_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B226_RECEIPT="$out/native.json" MOLLU_B226_REVISION="$(git rev-parse HEAD)" \
  go -C experiments/quantized test -p=2 -mod=readonly -count=1 -run '^TestBatch226ScaledNativeRemainder$' -v
python3.12 -B -m experiments.scaled_carry_replay
```
