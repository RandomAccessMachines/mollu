# Batch 223 · A correct protected remainder fails in weighted correction

The two signed taps recovered the six-bit remainder from the actual
encrypted B220 chart on one fresh key draw. The weighted correction
then had a **q-wrap quotient of −431** before relinearization and returned 111
in field 193, against a canonical control and reference of 58.
Reject the q-level correction that multiplies this remainder by the
existing encrypted value. The experiment stopped at the first failed
accuracy gate. [Frozen specification](223-protected-remainder-spec.md) ·
[Native receipt](../../benchmarks/batch-223-protected-remainder-raw.json) ·
[Log](../../benchmarks/batch-223-protected-remainder.log) ·
[Exact replay](../../benchmarks/batch-223-protected-remainder-replay.json)

## Encrypted remainder

The protected F40 gap used the nine separately encrypted B154 Q/K
inputs, the original coefficient ingress and the paid B220 selector.
At query `(259,421)`, head and feature zero, channel zero, the realized
address was 5,769 within the original guard. Its chart coefficient
was −86 after centering in field 193. The native QP difference
ciphertext carried 1,090 with sampled dense error. The receiver used
one realized signed Hamming-32 secret at degree 512. The P-limb lift
gave `z=η=96,336,853,160,643`, within `P/6`, and the exact round
gave `v=−1`, `k=0`, `r=31`. The torus phase was `0x7c00000000000000`.
[B220 donor and exact phase](220-protected-carrier.md) ·
[B222 guard and antiperiodic identity](222-carrier-carry.md)

The signed selector paid both external products at all 512 positions.
Nine Galois keys supported each of the two normalized constant
projections. The projected values were 1 and 31. The native product
and bias gave the exact field value 31, with a lifted constant
argument of 9,455,122,720 and maximum absolute lifted argument of
17,633,749,361. Each of the four stages checked all 512 ambient
coefficient residues. The independently enumerated signed table
contains 64 addresses. Its fixed guarded witness `η=1`, `D=1` gives a
nonzero correction of 74 modulo 193. [Native rotor and taps](../../experiments/quantized/stories_b223_remainder_test.go)

## First failing operation

The original weighted control returned 148 before and after relin,
with a zero wrap quotient. The freshly issued canonical **gain**
control reused the same encrypted value and returned 58 at both
stages. Each control checked all 1,536 centered quotient coordinates.

The candidate recoded the public P words and added the actual encrypted
remainder multiplied by `center_193(64⁻¹)=−3`. Its constant lifted
argument was −28,365,367,688 with the required residue `P⁻¹η mod 193`.
Every affine-plus-remainder phase coordinate and every q coordinate
of the original encrypted value agreed with its integer reference.
The one paid tensor and subtraction gave this coefficient-zero
decomposition. [Native correction and controls](../../experiments/quantized/stories_b223_weighted_correction_test.go)

| Selected argument | Exact value |
| --- | ---: |
| Correction from constant coefficients | −30,918,250,779,920 |
| Correction from off-constant negacyclic terms | 68,851,589,261,330 |
| Correction tensor before centering | 37,933,338,481,410 |
| Candidate before centering | −37,933,338,753,006 |
| Candidate centered modulo q | −22,100,997,695 |

The correction's off-constant contribution is a multiple of 193.
The unwrapped candidate gives 58 modulo 193. Centering adds
`431q` and changes that residue to 111 in the native decoder.
The constant contribution alone also exceeds the centered
q bound of 43,980,554,240. Dense value errors changed the wrap
further. The final candidate relinearization was skipped. This
isolates a precision failure **after** sampled rotor and remainder
correctness. It rules out admission of this serial correction at the
frozen profile and leaves alternative arithmetic and other
parameters open.

## Work and remaining scope

The original B220 key geometry serialized to 37,838,752 B. The
1,024 signed RGSW selectors added 33,751,040 B and the nine
shared Trace keys added 148,464 B. The complete inventory totaled
71,738,256 B, including one reused low relin key. The source
model counts 10,240 degree-512 q/P limb transforms for the signed
external products and 133 more for the projected tap switches and
remainder relin. It separates public monomial preparation, tensor
arithmetic, and trusted phase diagnostics. One actual donor carrier
used 21,984 physical external products, with a 1.471 s process-CPU
diagnostic. The additional rotor used 39.4 ms diagnostic process CPU.
No separate process peak or eligible timing was measured. B168's
full 32-query boundary used 64,493,158 serialized evaluation-key
bytes at its own parameters. Its timings cover a different workload.
[Paid CKKS reference](168-shared-weighted.md)

The exact B222 guard and two-tap formula remain useful for isolating
the failure. Go phase tests establish sampled correspondence at the
executed coordinates. The replay checks the published aggregate
arguments, operational counts, and source hashes. It has no private
secret or dense private phase arrays. Packed gain production, joint
related-key security, and uniform field-precision bounds remain open.
Prior work already supplies the functional bootstrapping building
blocks discussed in B220 and B222. A worthwhile next discriminator is
whether an error-suppressing evaluation of the two-tap product leaves
enough headroom for one same-value q tensor through the original
weighted gate.

## Reproduction

The compiled source was
[ef0ef358](https://github.com/RandomAccessMachines/mollu/commit/ef0ef3581ef277b21faedb2c13c00146235d8a02).
The local runs used macOS 27.2.1 ARM64 on Apple M1 Max, Go 1.25.2,
and Lattigo 6.2.0 under ordinary shared CPU reservations. The native
draw sampled fresh secrets and errors. The fixed inputs and exact
checks replay deterministically. [Compiled source inventory](../../benchmarks/batch-223-protected-remainder-source.json)

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
python3 tools/research_resources.py run --owner b223-build --kind build \
  --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly -c -o "$out/quantized.test"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized &&
  python3 "$lab/tools/research_resources.py" run --owner b223-native --kind verification \
    --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
    env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B223_SOURCE="$source_rev" \
    MOLLU_B223_FIXTURE="$out/fixture.json" MOLLU_B223_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
    MOLLU_B223_RECEIPT="$out/native.json" "$out/quantized.test" \
    -test.run '^TestBatch223(SignedTable|ProtectedRemainder)$' -test.count=1 -test.v)
```

`TestBatch223SignedTable` passed. The frozen native run exited 1
and produced its complete rejection receipt. On the integrated
revision, replay the archived draw with the command below.

```sh
python3.12 -B -m experiments.replay_b223_protected_remainder --verify
```
