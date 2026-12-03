# Batch 233 · Both native donor rotors pass the chart guard

The native B230 rotor reused the exact B220 selector bank and the
same rounded public input on one fresh encrypted F40 draw. Both
rotors passed the original qP carrier and selected `P/6` chart
guards. The fused path used the modeled **87,936 limb transforms**
against **263,808** for sequential, with **21,984** gadget
contractions each. Carry and the B228 weighted vector were outside
this trial. The result admits a paired downstream check.
[Frozen scope](233-native-block-rotor-spec.md) ·
[Native record](../../benchmarks/batch-233-native-block-rotor-raw.json) ·
[Exact replay](../../benchmarks/batch-233-native-block-rotor-replay.json)

## Actual encrypted pairing and precision

The pinned B223 donor encrypted the nine Q/K operands and computed
the undilated F40 gap for query `(259,421)`, head zero. A Go test
overlay replaces only its rotor call. The archived B223 source
stays byte-identical. The hook checks all 229 realized consecutive
blocks satisfy the ParamsUint2 one-hot-with-zero contract. Both
rotors receive the same body and 687 nonzero signed mask words
and the same row pointers. The pre/post bank serialization digest
matches the original issuer. The first native result returns to
the rest of the unchanged donor. There is no intermediate
reissuance. [Single-call overlay source](../../experiments/b233_donor_overlay.py) ·
[Paired native driver](../../experiments/quantized/stories_b233_block_rotor_test.go)

The actual rounded address is 5,776 within the original chart guard.
Both arms have the expected signed `P·X^(−5776)` phase with their
own residuals. Native and independent CRT reconstruction agree
on the complete 16,384-coefficient ambient carrier for each arm.
Applying the pinned chart weights independently to these residual
vectors agrees with the actual selected chart phase in field 193.
The centered chart code is −86.

| Same-input native observation | Sequential | Fused |
| --- | ---: | ---: |
| Maximum absolute carrier residual | 541,810,595,096 | 751,836,504,464 |
| Selected raw chart residual | +94,298,660,565,969 | −71,372,095,964,971 |
| Carrier and selected chart guards | pass | pass |
| Gadget contractions | 21,984 | 21,984 |
| Modeled limb transforms | 263,808 | 87,936 |
| Allocated bytes during the rotor bracket | 26,836,752 | 20,339,904 |

All 16,384 paired carrier errors differ, with maximum absolute
centered difference 909,023,655,522. The fused path has a larger
ambient maximum and a smaller absolute selected chart residual on
this draw. These observations give neither noise dominance nor a
uniform precision certificate. The original carrier threshold is
`floor(P/2)=2,251,799,813,881,856`, and the chart check is exactly
`6|η|≤P`. The exact B230 local-error law explains why same keys
and identical ideal monomials can still give different error
phases. [Exact block phase and error law](230-block-selector-fusion.md)

## Work and limits

The fused source-major kernel centers and extends each entering
strand once per nonempty block. Each raw qPR contraction is shifted
into the destination and subtracted from its source. Both output
components are lowered only after the raw sum is complete. The same
serialized selector bank has 33,888,336 B and the same complete
donor inventory has 37,838,752 B. The explicit raw qPR sums take
786,432 B. The full monomial coefficient table grows from
8,388,608 B to 12,582,912 B. Allocation volume records all allocated
bytes during each rotor call, including monomial preparation, and
can fall despite these larger particular buffers. Both arms run in
one process with the same bank. There is no separate resident-memory
or latency comparison. The modeled transform counts exclude public
monomial preparation, which runs at qP or qPR respectively.

Block-binary fusion follows the Lee–Min–Seo–Song construction and
the equivalent block kernel in pinned tfhe-go. This is sampled
native correspondence of the qPR implementation and its original
guards. The downstream B228 carry, retained F13 value, projected
gain, and all 64 active plus 448 padded residues still need a
same-bank differential. The complete B168 workload, joint key
security, and uniform precision remain separate obligations.
[Prior art and strongest ordering comparison](230-block-selector-fusion.md) ·
[Downstream vector gate](228-fused-constant-projection.md)

## Reproduction

The native launch used Apple M1 Max macOS ARM64, Go 1.25.2 and
Lattigo 6.2.0 under ordinary local verification lease
`2a7dc20d-984c-49da-8e1f-0cba58b69d38`. The tested source is
`64c4ce0482f2ef8857e9d9bd83246fb8532ee880`. The executable SHA-256
is `e21fdc2381ed4b68db90518e374439c41e36a9ebb718e1af77ad53d9ea079884`.
One pre-draw build failed from an incorrect module import path.
The corrected build and sole native launch passed. The compiled
centered-extension and signed-strand regressions passed, together
with the existing B230 small exact replay. Fixture construction is
deterministic. Native cryptographic randomness is fresh.
[Native log](../../benchmarks/batch-233-native-block-rotor.log)

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.b233_donor_overlay --out "$out"
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
python3 tools/research_resources.py run --owner b233-build --kind build \
  --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly \
  -overlay "$out/overlay.json" -c -o "$out/quantized.test"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized &&
  python3 "$lab/tools/research_resources.py" run --owner b233-native --kind verification \
    --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
    env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B233_SOURCE="$source_rev" \
    MOLLU_B233_FIXTURE="$out/fixture.json" MOLLU_B233_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
    MOLLU_B233_OVERLAID_DONOR="$out/donor-overlay.go" MOLLU_B233_RECEIPT="$out/native.json" \
    "$out/quantized.test" -test.run '^TestBatch233NativeBlockRotor$' -test.count=1 -test.v)
python3.12 -B -m experiments.block_selector_fusion --verify
python3.12 -B -m experiments.replay_b233_block_rotor --verify
```
