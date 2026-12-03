# Batch 220 · Encrypted gain lookup fails without wrapping

The real encrypted F40 carrier reaches a shared odd-ring lookup and
an encrypted F13 multiply. All sixteen weighted field outputs are
wrong, including before relinearization. The lookup's raw error changes
the decoded residue through final lowering. The sampled addresses stay
within their individual public guards and every decoder argument stays
inside the centered q interval. Close this serial single-state route at
the accuracy gate. [Frozen intervention](220-protected-carrier-spec.md) ·
[Raw result](../../benchmarks/batch-220-protected-carrier-native.json) ·
[Exact replay](../../benchmarks/batch-220-protected-carrier-replay.json)

## Encrypted lineage

B178's undilated coefficient ingress runs on the B154 Q/K fixture. Its
nine inputs are separately encrypted and it pays the dot, two Galois
steps, dense-to-sparse switch and projected short-secret switch before
rounding the 687-coordinate extracted LWE. The two selected lanes
belong to heads zero and one of query `(259,421)`. They select
coarse addresses 5,764 and −773, within [5,704, 5,830] and
[−834, −709]. The corresponding gap words are the same F40 integers
as B157. The ciphertext encoding and underlying key material follow
B178. [B178 ingress](178-module-sign-return.md) ·
[B157 slot producer](157-two-limb-gap.md)

A qP accumulator holds an encrypted interleaved degree-16,384 monomial
on 32 physical degree-512 strands. In each CMux, both qP digits
extend from their centered integer representatives into the auxiliary
`R=2305843009211662337`. The two native encrypted rows contribute
`R b` and `R b s` to the respective degree-zero and degree-one
phases, with independent additive errors. The external product drops R
and leaves P active. No secret coefficient is used for schedule choices.
The two states consume 21,984 external products each. Their maximum
deviations from the ideal P-scaled monomial are 562,897,588,018 and
568,852,969,850. The actual filter L1 norm times either measured
carrier peak stays at most 31,969,205,613,894,292 across the sixteen
readouts, below qP/2. No pre-inverse chart representative wraps
under this observed bound.

Each state serves both channels of all four fields. Public charts
and exact coarse-address codes come from the B201 chart. The selected
ciphertext flows through a readout with a field inverse and into the
weighted tensor without any intermediate reissuance. The real F13
difference is encrypted independently over qP and reused for that
field's two channels. Verify each tensor at constant coefficient
zero, all 1,536 centered lowering coordinates per output, and actual
degree-one BGV reads after the native relin. This is one weighted head
term. The Taylor correction, packed head sum, mean and successor
require their own work. [Checked implementation](../../experiments/quantized/stories_protected_carrier_test.go)

## Failure mechanism

The t-scaled tensor phase is
`(P·J + Gη)(D+tη_D)` modulo qP. For the decoder argument, let δ
be the local contribution from chart error and lowering and ρ be
the degree-two phase of the centered component remainders. The
checked identity is

```text
P δ = (Gη)(D+tη_D) − tρ.
```

Each no-wrap residue changes by `(Gη)[0]·D·P⁻¹ mod t` because the
value's ideal signal D is constant and the other contributions are
t-multiples. The first output in field 193, head zero and high
channel goes from 58 to 18, with δ equal to 153 modulo 193.
The largest absolute argument after relin is 1,973,727 against the
q midpoint 43,980,554,240. Exact signed CRT reproduces the incorrect
outputs in both channels of both heads. Lean proves the divisibility
criterion conditional on the exact integer quotient equation. The
backend phase and the chosen representatives were checked here on
one fresh key block. [Lean criterion](../../Mollu/SharedGainAlignment.lean) ·
[B218 exact witnesses](218-shared-field-readouts.md)

The first launch stopped when the independent chart oracle lost its
CRT outputs. Lattigo replaces the destination pointers of
`PolyToBigint`; the corrected oracle copies the reconstructed
integers. Independent source review also found an out-of-range power
for wrapped strides, such as mask +1 in output strand zero. The
corrected modulus is 1,024 and the regression checks all 1,048,576
signed shift and output-strand combinations. The centered-lift
regression agrees with big integers around both midpoint signs.
The only corrected launch used fresh randomness after that unusable
diagnostic. It completed every native phase check and failed the
application gate. No draw was replaced for failing accuracy.
[First execution receipt](../../benchmarks/batch-220-protected-carrier-diagnostic-failed.json)

## Work and comparison

The complete pilot evaluation-key inventory serializes to
37,838,752 B, of which 33,888,336 B is the selector bank.
This is serialized size. No deployment peak was measured.
A serial 256-address pass with no public zero digits would spend
5,627,904 physical external products and 67,534,848 single-limb
transforms before row interpolation or layout conversion. The two
sampled rotations consumed about 1.475 and 1.462 process-CPU seconds
including monomial preparation, in ordinary shared-host correctness
windows. B168's stronger, different full boundary paid for the
32-query CKKS projection in a 206.968 ms diagnostic median and
64,493,158 serialized evaluation-key bytes. The comparison explains
why this serial schedule does not warrant a full campaign.
[Paid CKKS control](168-shared-weighted.md)

Negacyclic CMux and the reusable output maps follow established
functional bootstrapping ideas. B218 supplies the specific
integer obstruction for this weighted receiver. The experiment
claims sampled implementation correspondence for that failure.
It supplies no joint RLWE or KDM security conclusion for its
source switches, qPR binary rows, sparse receiver or relins.
[Efficient FHEW Bootstrapping](https://eprint.iacr.org/2022/198) ·
[Multi-value bootstrapping](https://doi.org/10.1007/978-3-030-12612-4_6)

## Reproduction

Run from the checkout at
[b0a3d4e](https://github.com/RandomAccessMachines/mollu/commit/b0a3d4eb2df7b0402ffbb3668e92733db85e5a46).
The native receipt used macOS ARM64 on Apple M1 Max, Go 1.25.2,
GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2500MiB and Lattigo 6.2.0.
Input operands were public pinned fixtures. Keys and native error
draws used fresh entropy. The unique receipt path must be unused.

```sh
lab=$PWD
out=$(mktemp -d)
python3.12 -B -m experiments.protected_carrier_fixture --out "$out/fixture.json"
GOMAXPROCS=2 go -C experiments/quantized test -c -o "$out/native.test"
source_rev=$(git rev-parse HEAD)
(cd experiments/quantized &&
  GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B220_SOURCE="$source_rev" \
  MOLLU_B220_FIXTURE="$out/fixture.json" \
  MOLLU_B220_QK="$lab/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B220_RECEIPT="$out/native.json" \
  "$out/native.test" -test.run '^TestBatch220(CenteredExtension|StrandWrap|ProtectedCarrier)$' -test.count=1 -test.v)
```

Use `python3.12 -B -m experiments.replay_protected_carrier --verify`
on the integrated revision. Exit success of the native diagnostic
records completed checks of the mechanism. The separately recorded
application gate determines candidate admission.
