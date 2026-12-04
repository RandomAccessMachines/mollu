# Batch 304 independent review

The frozen fresh-client comparison stopped on a CI-CKKS precision
refusal before obtaining a matched pair. Early-drop BGV passed the
calibration and holdout requests it executed. The strict timing
acceptance command rejected the new bundle and the frozen stopping rule
closed the series.

I reviewed frozen specification `7cd74b266e9d4b48599e5594c6460f3e3593fe9b`
and compiled source `16dab001a11e74082e564894f8b7cda502e34d9c`.
Both arms use the same ordered 4,096-feature-vector holdout and the
separate 4,096-vector warmup. I regenerated and hashed both ordered
feature sets independently and checked that they shared zero rows.
The holdout order is 1,024 confirmation, 512 pilot and 2,560 synthetic
rows. Each request shares one fresh client secret across its 4,096 rows
and delivers ten scores per row. Repetition would vary client entropy
on a fixed public input, with one pair as the experimental unit.
The B303 CI multiplier 96 passed two prior encrypted holdout draws.
Its calibration screen tested clear encoded headroom.

The timed boundary starts before secret-key generation and includes the
encryptor, decryptor, full-Q input and Q0 release encoder bindings,
encoding, encryption, both tight packet round trips, both trained
polynomial layers and their drops, release, centering and rounding. Both
profiles preload public weights, codec and frame descriptors, and
serial workspaces. Diagnostics run outside wall timing. They check
coefficient and metadata round trips with independent coefficient
backing, every hidden and released coordinate, integer scores, public
plan stability and distinct serialized client keys. The packet headers
are pre-agreed and transfer is in-process. The protocol records
cumulative allocation. Peak live memory and matched security between
the two ring and modulus configurations remain open.

I reproduced the recorded request/reply lengths from the actual
64 degree-one input columns and ten degree-four output columns.
Each frame includes 32 header bytes. With N = 4,096, the request
uses 100 summed bits per coefficient for BGV and 106 for CI. The
Q0 reply uses 50 and 58 bits respectively. This gives
6,553,632 + 1,280,032 bytes in A and 6,946,848 + 1,484,832 in B.
The observed tight format uses 598,016 fewer bytes in A, or 7.09249%
relative to B. Both profiles use zero evaluation-key bytes.

## First refusal

Bundle UUID `123e2e5a-a299-4584-a006-334fdda8f2e9` records one
A/B block with A warmup, A holdout and B warmup, in that order.
All three serialized-client uniqueness checks passed. A's hidden and
released score errors were zero in both requests. B's maximum hidden
error was 0.0012331208873384014. B had two final calibration coordinates
above 0.25, zero nonfinite coordinates and zero wrong rounded scores.

I reconstructed the largest violating coordinate directly with exact
integers. Calibration slot 840 uses the little-endian two-bit symbols
from SHA-256 of the frozen calibration domain and the slot ordinal.
The archived model has SHA-256
`ec17a8708505032fce8997bd49545f43a8a368ed646211d7a784197b653328ab`.
The first trained layer gives
`[-24,-13,5,2,-17,-2,20,-19,-21,28]`. Final score column 9
has bias 545, linear contribution 2,170 and square contribution
2,245, totaling 4,960. The observed complex value was
`4959.71696667299 + 1.414978511459855e-12 i`, at recorded distance
0.2830333270103438. That violates the frozen pre-round contract.
The receipt localizes the first refusal to final score precision
on this calibration draw. The relative contributions of propagated
hidden error, the second drop and release error remain unresolved.

## Eligibility and reproduction

The archived launch used Go 1.25.2 on Darwin arm64, GOMAXPROCS=1,
GOGC=100 and GOMEMLIMIT=2200MiB. I independently checked the
campaign and stdout hashes, execution UUID, source identity,
expected-manifest digest, executable hash and observed parent/PID
binding. The reservation covered execution. All three process
observations parsed, recorded zero sampled interference and had a
maximum covered gap of 0.967799709 seconds. The executable returned
1 after writing the refusal. Provenance passed and numerical
acceptance failed. The driver stopped immediately after the refused
warmup and the replay rejected timing eligibility. Whole-transaction
latency and the joint target remain unevaluated.

```sh
bundle=benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9
python3.12 -B -m unittest experiments.test_b304_dense_fresh_client
python3.12 -B -m experiments.replay_b304_dense_fresh_client "$bundle" --verify-summary
python3.12 -B -m experiments.replay_b304_dense_fresh_client "$bundle" --require-eligible
```

All five focused replay regressions passed. Summary replay recovers the
refusal. The eligibility command is expected to exit 1. Campaign
SHA-256 is `dc05251105cc1aa6ab351d22d0a7dff08c29b3df8750544b75fd29b4e76e3cbd`.
This review used source inspection, independent fixture and receipt
arithmetic and Python replay of the archived execution.

[Frozen protocol](../batches/304-dense-fresh-client-spec.md) ·
[Bound evidence](../../benchmarks/batch-304-dense-fresh-client/123e2e5a-a299-4584-a006-334fdda8f2e9/) ·
[Prior CI scope](../batches/303-ci-scale-spec.md)
