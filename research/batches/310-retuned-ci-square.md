# B310 · The retuned CI continuation fails the live square gate

The selected CI-CKKS profile preserved the hidden values, ten original
integer scores and live score contrast in all six fresh draws. Every
one of its **24,576** completed square slots exceeded the strict
half-unit complex-error gate and rounded to the wrong integer. The
experiment closes this particular control at the degree-eight Q0
release. Its native receipt verifies the full operation and packet
boundary while leaving the exact cause of the large error unresolved.
[Frozen protocol](310-retuned-ci-square-spec.md) ·
[Exact slot replay](../../benchmarks/batch-310-retuned-ci-square-replay.json)

## Public selection and realized path

The two independent public panels reproduce square sums
20,767,615,347 and 20,763,660,119 over 4,096 inputs each. Their exact
rounded mean gives the shared square center 5,069,736. The native
clear-coefficient screen admitted every roster entry. The frozen
first-admitted rule therefore selected
`q_square = 2251799813554177`. The selected row's public coefficient
peaks were 60,997,755,217,966,016 and 62,844,638,686,408,216,
both within `3Q0/8`. These measurements concern clear encodings of
the public panels. They do not bound the masked tensor phase or its
lowering error.

N4096 CI uses Q
`(288230376150876161,2251799813554177,17592185438209,17592186028033)`
and empty P. Both original layers kept their drops in order. The
server copied the ten original heads from Q1 to Q0 at their score
scale, restored the trained score-center difference 206 on the live
Q1 contrast, and squared the degree-four ciphertext. It subtracted
the enlarged public square center before rounding away
`q_square`. The degree-eight square at Q0 was serialized and
reopened separately, and the trusted decoder restored the center.
The input, hidden and score scales were near `2^44`, with the
post-square release scale near `2^37`. The replay checks the actual
128-bit scale arithmetic and the frame-binding hash for all three
frames. The driver checks their active levels, degrees, slots and
metadata.
[Native execution](../../experiments/quantized/two_stage_b310_retuned_square_test.go) ·
[Realized basis, public screen and frame binding](../../benchmarks/batch-310-retuned-ci-square-replay.json)

## Square refusal

| Frozen cohort | Fresh draw | Maximum live contrast error | Maximum absolute complex square error | Square slots outside gate |
|---|---:|---:|---:|---:|
| B303 synthetic | 0 | 0.009877 | 231,882,660 | 4,096 |
| B303 synthetic | 1 | 0.020929 | 334,354,392 | 4,096 |
| B301 mixed | 0 | 0.014699 | 194,298,236 | 4,096 |
| B301 mixed | 1 | 0.015175 | 269,745,827 | 4,096 |
| B301 mixed | 2 | 0.011312 | 194,357,645 | 4,096 |
| B301 mixed | 3 | 0.020980 | 232,960,744 | 4,096 |

The hidden and original score maxima were about `2.7420e-7` and
0.030552. The smallest observed square error across all attempts was
93.8167. In the largest-error lane, B303 draw 1 slot 342, the decoded
real part was 336,367,952.77178216 against the exact square 2,013,561.
Every observation was finite. The replay reconstructs all target
squares from the pinned integer model and the exact ordered inputs.
It tests each observed complex magnitude squared as an exact rational
of the two stored binary64 words and checks native nearest-integer
rounding. The preceding endpoint receipts preserve maxima, witnesses
and counts, so replay at those gates checks the recorded witnesses
against the same exact references.
[Byte-preserved native JSON, gzip](../../benchmarks/batch-310-retuned-ci-square-raw.json.gz) ·
[Gate implementation](../../experiments/replay_b310_retuned_ci.py)

The largest tested input margin has magnitude 14,588. Even granting
the full 0.25 complex contrast-error envelope, ideal complex squaring
of that perturbation alone gives error at most
`2 * 14588 * 0.25 + 0.25^2 = 7294.0625`. The recorded peak errors
are far larger. This separates contrast approximation alone from
later numerical behavior. It leaves multiplication, representative
choice, the centered square offset and the last rescale to the
same-draw phase diagnostic.

## Wire scope and follow-up

The actual tight request, original reply and square reply used
12,910,624, 1,484,832 and 267,296 bytes respectively in every draw.
The full packet total for the rejected profile was **14,662,752 B**
with zero evaluation-key bytes. This is a footprint observation for
the failed profile. The accuracy admission required for an equivalent
timing comparison with retained BGV was unmet. The run supplies no
latency, matched-security or encrypted-successor equivalence
result.
[Retained BGV qualification scope](309-retained-bgv-square.md)

The next diagnostic keeps the realized profile and separates the
degree-eight tensor and public center subtraction from the subsequent
Q1-to-Q0 lowering on the same encrypted lineage. Measuring both
phases can distinguish a failure already present at the tensor from
one introduced in the last drop.

## Reproduction

The completed native run used Go 1.25.2, Lattigo 6.2.0 and macOS
arm64 with GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=2200MiB.
Compiled revision `d3711011a0758406fa2f4b9889a54781d312a0a7`.
Binary SHA-256
`fdd856f96a0ecb9331b85f97bcf41828add390bb9462df95e3289e077b936cb6`.
The decompressed native JSON SHA-256 is
`fc251b94f0749779b4cb2dde6d384df9323dec82605c7cf72e37ed03b47e1489`.
The Go harness completed and retained all six refusals. The
numerical verdict in the artifact is false.
[Native execution log](../../benchmarks/batch-310-retuned-ci-square.log)

```sh
python3.12 -B -S -m experiments.replay_b310_retuned_ci --verify
```

A reproduction on the clean compiled revision can issue new secrets
under the same frozen parameters. The optional `--raw` argument
lets the replay check a fresh uncompressed receipt.

```sh
output="$(mktemp -d)"
python3.12 -B tools/research_resources.py run --owner mollu-b310-ci-square \
  --kind verification --cpu 1 --ram-mib 2600 --scratch-mib 120 --wait-seconds 25 -- \
  env GOENV=off GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB \
  MOLLU_B310_SOURCE="$(git rev-parse HEAD)" MOLLU_B310_OUT="$output/native.json" \
  sh -eu -c 'cd experiments/quantized && go test -mod=readonly -p=1 -c -o "$1" . &&
    "$1" -test.run="^TestBatch310RetunedCISquare$" -test.count=1 -test.v' sh "$output/quantized.test"
python3.12 -B -S -m experiments.replay_b310_retuned_ci --raw "$output/native.json" --binary "$output/quantized.test"
```
