# Batch 236 · The packed standard CKKS reply passes

Standard CKKS returned all ten scores for each of the 512 encrypted
queries in two ciphertexts, with zero rounding errors in eight
native batches. The full tight request and reply fell from
8,431,680 B to **7,243,840 B** at the same empty evaluation bank.
Both BGV and real CKKS missed their unchanged gates with the full
eight-column packing. This establishes a stronger standard CKKS
transport baseline for the complete trained classifier.
[Frozen protocol](236-keyless-packed-reply-spec.md) ·
[Raw qualification](../../benchmarks/batch-236-keyless-packed-reply-raw.json)

## Phase and output contract

All three profiles reuse both B049 nonlinear layers and the actual
original output arrays. For ciphertexts under the same dense owner
key, decryption commutes with each public monomial and with their
sum even at terminal degree four. In a negacyclic ring, shifted
coefficient cosets carry distinct ideal signal polynomials. The
standard CKKS branch also uses the positive `X^2048` imaginary
unit. A deterministic pinned decode checks its sign at all 512
subring slots. The small standard and real NTT tests recover all
64 transparent coefficients across the eight module lanes.
[Native driver](../../experiments/quantized/two_stage_packed_reply_test.go)

Real CKKS's exact triangular inverse follows from
`c_a c_b = c_(a+b)+c_(a−b)` for nonzero indices, with `c_0=1`
as the separate identity convention. Applying `c_r` to a sparse
column puts the second contribution in the complementary residue
class. Back substitution reconstructs the noiseless values.
The same recurrence can integrate off-coset noise.
BGV requires compatible centered representatives as well as
disjoint ideal messages. The negative observations separate
correct polynomial packing from stable native release.
[Conjugate-invariant CKKS](https://eprint.iacr.org/2018/952) ·
[HERMES module basis](https://opencryptology.org/2023/1244)

| Unchanged trained classifier profile | Ten-column release pass | Packed release pass | Maximum packed real/absolute error | Wrong packed scores | Actual packed total bytes |
| --- | ---: | ---: | ---: | ---: | ---: |
| BGV 106 | 8/8 | 0/8 | 380,058 | 34,816 | 7,218,240 |
| Standard CKKS 106 | 8/8 | 8/8 | 0.08381 | 0 | 7,243,840 |
| Real CKKS 106 | 8/8 | 0/8 | 17.70773 | 320 | 7,243,840 |

All 24 original and hidden gates pass. Standard CKKS also passes
the stricter joint packed-pair complex gate with a maximum error
of 0.09850 against 0.25. The BGV and real CKKS byte counts are
emitted frame lengths from rejected profiles. Use the B049
10-column BGV and real CKKS controls until a new qualification
passes. Accepted packed standard CKKS sends 1,059,840 B fewer
bytes than the earlier passing tight BGV transaction. The new
comparison must charge reply combining and decoding before
reusing any latency ranking.
[Strong original BGV and real controls](../decisions/batch-049.md)

Each profile used two independent symmetric key draws. Within
each draw, both reply formats came from the same evaluated
ciphertexts on the extrema, pilot, and two confirmation batches.
The frame check matches the complete NTT arrays and metadata
after packing and opening. The request remains 6,946,848 B in
every case. The evaluation-key bank remains empty. Reply stage
clocks are diagnostic correctness instrumentation on one local
CPU. A bandwidth-and-CPU claim across profiles requires a new
matched complete run.

## Reproduce

Compiled source
`22d4422fe168aea84405d9960e20febff926fb9a`. Native binary
SHA-256 `595334def1b5cf4b3d6b19e1dc5ca112809755297455cff5d7722b309bbcd7a1`.
Raw SHA-256 `2fa9131f2bb60f7ba36f816a6e5c53660e9def630518b99f17eb9778a017ca16`.
The single frozen launch used Apple M1 Max macOS ARM64, Go 1.25.2,
Lattigo v6.2.0 and ordinary lease
`54c2d64a-3ceb-4ea3-91ac-0047870162e1`. The Go qualification
exited nonzero after preserving the full rejected and accepted
profiles. The initial pre-draw compile caught a constructor
argument order error and the corrected transparent tests passed.
[Execution log](../../benchmarks/batch-236-keyless-packed-reply.log)

```sh
python3.12 -B -m experiments.replay_b236_packed_reply
lab=$PWD
out=$(mktemp -d)
python3 tools/research_resources.py run --owner b236-build --kind build \
  --cpu 2 --ram-mib 3000 --wait-seconds 60 -- \
  env GOMAXPROCS=2 go -C experiments/quantized test -p=2 -mod=readonly -c -o "$out/quantized.test"
src=$(git rev-parse HEAD)
(
  cd experiments/quantized
  python3 "$lab/tools/research_resources.py" run --owner b236-qualified-replies \
    --kind experiment --cpu 1 --ram-mib 3000 --wait-seconds 60 -- \
    env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB MOLLU_B236_SOURCE="$src" \
    MOLLU_B236_RECEIPT="$out/native.json" \
    "$out/quantized.test" -test.run '^TestBatch236Reply' -test.count=1 -test.v
)
```
