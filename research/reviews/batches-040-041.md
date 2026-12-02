# Independent review of Batches 040 and 041

The frozen model and exact replay agree on a widest centered
radius of 21,267. The termwise radius is 25,914 before centering
and 25,456 afterward. All three select 65,537 at both tested ring
degrees. The clear fit accuracy is 1,670 of 1,797 test labels.
The network-free exact replay checks the score envelopes and the
scored fixtures. It leaves full test-set accuracy reproduction to
the pinned UCI archive path. [Model](../../benchmarks/batch-040-centered-digits-model.json) ·
[Frozen classifier](../batches/040-centered-integer-classifier.md)

## Packed comparison

Both B040 arms consume the same graph and physical key geometry
at the passing two-limb profile. BGV uses two CRT rows. CKKS
uses the real and imaginary coordinates of the same score pairs.
The neighbor square operates on the real input in CKKS and on two
copies of the input in BGV. Both return five ciphertexts, provision
six Galois keys and a relinearization key, and keep level 1. CKKS
carries the delayed `2^84` score scale. The 0.25 gate applies to
each scalar score coordinate. It guarantees nearest-integer recovery
after adding the public midpoint on the tested inputs.
[Passing correctness](../../benchmarks/batch-040-balanced-correctness.txt)

| Queries | BGV median online | CKKS median online | Median case-and-block BGV / CKKS | Range of ratios |
| ---: | ---: | ---: | ---: | ---: |
| 16 | 38.6050 ms | 38.6668 ms | 0.99636 | 0.97178–1.00796 |
| 32 | 38.7672 ms | 38.5761 ms | 1.00574 | 0.99650–1.03137 |

The ratio column pairs records by width, fresh-key block index and
case order. Each width has eight observations per scheme from two
independently issued keys with AB/BA block order. The 32-query arm
re-encrypts the same public image set on each trial. These are
descriptive unreserved observations with no consistent online gain.
Both arms serialize 5,506,630 key bytes, 262,478 input bytes and
1,312,390 output bytes. Preparation, diagnostics and serialization
are separate from online evaluation. The recorded decode time is
for the centered slot arrays. Nearest-integer rounding and public
midpoint addition are outside the timer. The recorded allocations
are process-wide sample-loop deltas. Concrete security and live
residency were unmeasured. [B040 raw observations](../../benchmarks/batch-040-balanced-m1-max.json)

## Basis and bounds

The two class-9 witnesses score −20,139 and 20,822 and share residue
20,822 modulo 40,961. Each of the other nine residues differs between
the two inputs. The witness establishes ambiguity for a decoder
whose only score information is the class-9 residue. It leaves
possible recovery using the other residues, input data or other
side information open.

Replacing score 9 with the total while retaining scores 0–8 is
unimodular. The near-constant total is consistent with the ridge
fit. The sum of the one-hot targets is one, whose unique solution
has zero slopes and intercept one under this penalty. Coefficient
rounding perturbs that relation. The exact dynamic program on the
actual summed integer coefficients gives the total interval
`[-1905,8769]`, and the widest retained interval gives the
40,147 minimum odd capacity. At (N=4096), the transformed scores
fit the 40,961 batching prime.
[Witness and transformed interval receipt](../../benchmarks/batch-041-joint-digits-basis.json)

Both Lean interfaces match their frozen arithmetic statements.
The half-open-interval inequalities imply positive modulus. The
lift proof uses congruence after subtracting the lower endpoint.
The recovery theorem assumes the retained scores are exact and
constrains only the sum through that interval. The test at modulus
7 recovers an omitted score of 19. The proofs cover the integer
decoder after modular evaluation. They leave the fitted range,
encryption noise and the Go implementation outside their scope.
[Frozen statements](../batches/041-joint-score-recovery.md) ·
[Lean source](../../Mollu/ScoreBasis.lean)

## Encrypted scope and disposition

All 12 arms across Q58/P50, Q54/P54 and Q36+37/P35 fail their first
final score checks. The earliest Q58/P50 receipt omits decoded
intermediate gates. The two follow-ups show correct input and
neighbor-square checkpoints, leaving the first discrepancy within
the remaining classifier stages. Successful Go process exit is
part of the diagnostic contract and each arm reports its own
correctness status. [Q58/P50](../../benchmarks/batch-041-single-58-50.json) ·
[Q54/P54](../../benchmarks/batch-041-single-balanced.json) ·
[Q36+37/P35](../../benchmarks/batch-041-two-limb.json)

The wider (N=4096) Q44+44/P45 control passes both tensoring paths
and both bases. Each covers 56 logical fixture records with 55
distinct pixel vectors. The class-9 maximum is both an extremal
fixture and one of the collision witnesses. The joint path checks
all ten reconstructed scores, including the omitted coordinate.
Each arm serializes 2,754,118 evaluation-key bytes, a 131,406-byte
input and five outputs totaling 657,030 bytes. This establishes
sampled correctness of joint recovery at the lower plaintext prime
and unchanged serialization at the wider ciphertext profile. The
control uses separate key draws with a fixed arm order. No timing
ranking or CKKS comparison at this degree follows. The three
narrow profiles have no passing arm. Any new intervention should
locate error at weighting or within the sum and compare with the
wider arm before retrying a narrow shape.
[Wider encrypted control](../../benchmarks/batch-041-wide-control.json)

```sh
python3 -m experiments.centered_digits --verify benchmarks/batch-040-centered-digits-model.json
python3 -m experiments.joint_score_basis | diff - benchmarks/batch-041-joint-digits-basis.json
```

I ran these exact replays and independently recomputed the table,
collision, and fixture counts from the raw artifacts. Go results
come from the linked receipts. Lean scope was checked against the
source and frozen statements.
