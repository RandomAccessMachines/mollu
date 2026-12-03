# Batch 234 · The fused donor passes the protected weighted vector

Both native donors and the prepared control returned the correct
64 active and 448 padded residues before and after relinearization
on one matched encrypted draw. The fused donor kept B230's
three-to-one reduction in modeled donor limb transforms with the
same realized bank. The two charts produced different carry inputs
and both completed their own protected correction. Retain the
fused donor for this one-head field contract. The complete serial
deployment still has no matched workload win.
[Frozen scope](234-weighted-block-donor-spec.md) ·
[Native record](../../benchmarks/batch-234-weighted-block-donor-raw.json) ·
[Exact replay](../../benchmarks/batch-234-weighted-block-donor-replay.json)

## Exact boundaries and pairing

The pinned B223 ingress supplied one encrypted F40 request for
query `(259,421)`, head zero, and selected address 5,762 under the
original guard. Sequential and fused donors shared the same body,
687 nonzero signed public masks, 229 checked one-hot source blocks
and qPR row objects. Each carrier passed an independent exact CRT
phase reconstruction across all 16,384 coefficients. The selected
chart reconstruction gave centered code −86. Both carrier peaks
were below `floor(P/2)` and both selected chart errors satisfied
`6|η|≤P`. [B233 native donor](233-native-block-rotor.md)

The B228 overlay issues the signed H32 bank and nine Trace keys
once. The peer uses the same key objects and checked serialization
digests. Both arms and the native prepared reference use the same
relin and exact q limb of one independently encrypted QP F13 vector.
The prepared control issues a fresh canonical **gain** and serves
only as a reference. The original B223 setup still issues its
unrelated scalar diagnostic value. No weighted arm uses it.
[Native driver](../../experiments/quantized/stories_b234_weighted_block_donor_test.go) ·
[Pinned overlay generator](../../experiments/b234_weighted_overlay.py)

Each protected arm extracts its own centered P phase, verifies all
2,048 coefficients of the signed four-strand carry, and checks
1,024 component divisions and 512 degree-one quotient phases.
One fused Trace acts on its actual quotient plus unprojected carry.
The checker recomputes the complete dense negacyclic gain-value
product and the added relinearization phase for all coordinates.
Projected-gain and pre-relin checks run before their successors.

| Same-input observation | Sequential donor | Fused donor | Prepared gain |
| --- | ---: | ---: | ---: |
| Donor peak absolute carrier residual | 541,628,884,333 | 705,082,800,050 | N/A |
| Selected raw chart error `η` | −196,998,180,001,121 | −141,141,912,461,981 | N/A |
| Rounded P sum `v` | 123 | −192 | N/A |
| True carry `k` | +2 | −3 | N/A |
| Selected quotient `J−k` | −88 | −83 | N/A |
| Galois actions for the final gain | 9 | 9 | 0 |
| Maximum absolute weighted argument after relin | 642,698,685 | 338,437,080 | 29,461,257 |
| Active and padded residues correct at each stage | 64 + 448 | 64 + 448 | 64 + 448 |
| Coefficient wraps before / after relin | 0 / 0 | 0 / 0 | 0 / 0 |

The first weighted residue is 58 in all arms. The sequential
argument peak before relin was 642,698,685. The fused peak was
338,436,308. The lower peak weighted argument on the
fused branch is one observation. Its higher upstream peak and
different carry make it particularly important to keep the stage
errors separate. The archived B230 block-law proof is conditional
on the one-hot support and centered phase model. The native draw
supplies sampled correspondence and no uniform decoded guarantee.
[Exact same-bank block law](230-block-selector-fusion.md) ·
[Strict carry arithmetic](../../Mollu/CarrierCarry.lean)

## Cost and next decision

The realized selector, Trace and relin closure totals **71,738,256 B**
serialized. Both donor modes use the same closure and 21,984 raw
gadget contractions. The B233 geometry accounts for 263,808
versus 87,936 donor limb transforms before monomial preparation.
Both continuations pay 4,096 signed external products, one Trace,
one weighted tensor and one final relin. No separate loaded-memory
or eligible latency measurement was taken. The existing CPU
B168 complete projection serializes to 64,493,158 B of keys at its
different boundary and parameters. B234 exceeds that storage
reference before full-head assembly. [B168 complete workload](168-shared-weighted.md)

The useful next discriminator is whether the protected F40
producer can reduce work across the actual eight-head address
roster before independent extraction, while keeping each carried
chart and paid weighted output. Repeating this scalar-address
serial schedule across heads would retain the work and key
obstacles. The one-hot update follows existing block-binary blind
rotation. Novelty and joint security remain unestablished.
[Block-binary prior art](https://eprint.iacr.org/2023/958) ·
[Rejected degree-scaled independent packing](229-packed-selector.md)

## Reproduction

Native Go 1.25.2 and Lattigo 6.2.0 ran on Apple M1 Max macOS ARM64
under ordinary local verification lease
`814abac1-8cd1-42fb-a996-ff8dc51ef8be`. Source `f986787374a7a29b403e93c1e82a5e5283729610`
builds the recorded overlay binary with SHA-256
`3a19465f54e08465d5ec452364784057d2804c677a834bae9b09cb800ebdbe03`.
`TestBatch234DeferredCarrierGate` passed before the sole encrypted
draw. The three native subtests passed. Fixtures are deterministic
and the key and error draws use fresh entropy. New runs produce new
native receipts. The archive command below replays the one recorded
draw. [Native log](../../benchmarks/batch-234-weighted-block-donor.log)

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.b234_weighted_overlay --out "$out"
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
python3 tools/research_resources.py run --owner b234-build --kind build \
  --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly \
  -overlay "$out/overlay.json" -c -o "$out/quantized.test"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized &&
  python3 "$lab/tools/research_resources.py" run --owner b234-native --kind verification \
    --cpu 2 --ram-mib 4096 --scratch-mib 768 --wait-seconds 90 -- \
    env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B234_SOURCE="$source_rev" \
    MOLLU_B234_FIXTURE="$out/fixture.json" MOLLU_B234_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
    MOLLU_B234_VALUES="$lab/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
    MOLLU_B234_OVERLAID_DONOR="$out/donor-overlay.go" MOLLU_B234_OVERLAID_CARRY="$out/carry-overlay.go" \
    MOLLU_B234_RECEIPT="$out/native.json" "$out/quantized.test" \
    -test.run '^TestBatch234WeightedBlockDonor$' -test.count=1 -test.v)
python3.12 -B -m experiments.replay_b234_weighted_block_donor --verify
```
