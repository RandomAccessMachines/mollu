# Batch 225 · One low-basis product after the carry

An early centered quotient turns an unaligned chart error into a
small integer carry. On the prepared four-field receiver, adding
that carry before weighting recovers all 16 selected residues
with one q tensor and relin. A re-encoded remainder yields the
same 16 residues using the fused map. These are checks with
fresh, low-noise inputs from the trusted test issuer. B227 checks
an actual protected carry under this same q-only receiver law.
[Frozen scope](225-early-carry-spec.md) ·
[Native receipt](../../benchmarks/batch-225-early-carry-native.json)

## Early modulus division

Use a canonical chart g on qP with `tφ(g)=P J+η` modulo qP.
Take the centered remainders `ρ_i` of the two components of
`W=t·g`. Their lifted ordinary phase satisfies
`ρ₀+ρ₁s=η+P K`. Dividing the corrected component words by P
and scaling by t⁻¹ at q leaves the exact phase
`t⁻¹(J−K)` modulo q. The missing `K[0]` can be added with a
compatible canonical carry. The original realized value uses the
same q limb and key. With a constant ideal D, the other gain
coefficients enter the selected convolution only through multiples
of t. The q no-wrap condition still applies to the full dense noise.
[Lean statements and proof](../../Mollu/EarlyCarryQuotient.lean)

The fused map incorporates the public rounded `t⁻¹·l(V+32)`
correction in the forward transforms of the quotient. It subtracts
`l·rCT` using the same realized prepared remainder as the unfused
control, with `l=center_t(64⁻¹)`. The two paths agree word for
word on the retained basis and the old quotient agrees with pinned
native `ModDownQPtoQNTT`. The carry and remainder controls use
different encrypted inputs, so their field agreement is a separate
test. The centered field representative can amplify dense errors
in a genuinely protected r. B226 measures that case.
[B226 measured failure](226-scale-invariant-carry.md)

## Fresh prepared ciphertexts

The 16 cases use B220's two realized addresses, both chart
fragments and all four fields. Charts have fresh native masks and
explicitly injected raw phase error. The selected error takes each
B220 reference plus the fresh t-scaled encryption error. Each
prepared chart has 433–445 nonselected error coordinates outside
half P. This checks the integer quotient with unwrapped ambient
errors rather than assuming the entire chart fits the selected
carry guard. One native H32 key and a 16,480 B relin serve the
entire corpus. All control products share the respective original
realized value input.

| Receiver | Selected exact replies | Peak absolute checked decoder argument |
| --- | ---: | ---: |
| Ordinary late qP product | 0/16 | 2,867,303 |
| Early quotient, carry omitted | 3/16 | 2,893,105 |
| Early quotient, prepared carry | 16/16 | 162,128,959 |
| Early quotient, fused prepared r | 16/16 | 606,709,259 |
| Fresh canonical q chart | 16/16 | 81,842,663 |

All rows remain within q/2. The uncorrected early successes are
precisely the three zero carries. The ordinary late path
reproduces the 16 unaligned residues from the B220 calibration.
The early receiver costs two component P inverse transforms, two
forward q transforms, one q tensor and one relin. A late weighted
correction would also need the original qP tensor and degree-two
lowering. The protected carry and its keys are omitted from this
prepared arm. Process measurements in the receipt are diagnostic.
This mathematical placement is specific to the target constant
value. It does not supply correct entire gain polynomials for a
general packed value. [Independent verification](../reviews/batch-225-independent.md)

## Reproduction

The one prepared draw used Apple M1 Max macOS ARM64, Go 1.25.2
and Lattigo 6.2.0. Compiled revision
`0af976f42335af50a42d0d234c5e9badafd7bb0e`. Raw SHA-256
`2f9f9f2a79ac15f6af3c83917862d97c1d1526c98c733dd3c767de627ca78d13`.
The harness binds actual executable, public fixture hashes and
source revision. It takes no private deployed input.

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
python3.12 tools/research_resources.py run --owner mollu-b225-prepared --kind experiment \
  --cpu 2 --ram-mib 4096 --scratch-mib 512 --wait-seconds 90 -- \
  env GOMAXPROCS=2 GOMEMLIMIT=2500MiB GOGC=100 \
  MOLLU_B225_FIXTURE="$out/fixture.json" \
  MOLLU_B225_CALIBRATION="$lab/benchmarks/batch-220-protected-carrier-native.json" \
  MOLLU_B225_RECEIPT="$out/native.json" MOLLU_B225_REVISION="$(git rev-parse HEAD)" \
  go -C experiments/quantized test -p=2 -mod=readonly -count=1 -run '^TestBatch225PreparedEarlyCarry$' -v
python3.12 -B -m experiments.early_carry_replay
source tools/lean-env.sh
lake env lean Mollu/EarlyCarryQuotient.lean
```
