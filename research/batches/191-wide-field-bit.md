# Batch 191 · A paid bit return and a rounded-sum obstruction

The native wide-field CMux returns the four sparse
diagnostic bits at Q1 on both tested keys. Ordinary
component rounding followed by one fixed LUT still
cannot cover the guarded workload. Every dyadic
refinement that leaves the chosen field fully split
has an exact collision. The projected complete native
bank exceeds B168 before the value circuit.
[Frozen protocol](191-wide-field-bit-spec.md) ·
[Native raw](../../benchmarks/batch-191-wide-field-bit-raw.json) ·
[Exact replay](../../benchmarks/batch-191-wide-field-bit-replay.json)

## Native sparse return

At degree 16,384, use the same wide BGV plaintext field
t=70,368,744,570,881, two existing wide ciphertext
primes and one auxiliary prime. The source is a legal
synthetic low-ring phase matching B190's exact guard.
At the 32,768-cell input grid the four B190 sparse
witnesses give the correct clear signs. RGSW encryptions
of the associated binary secret coefficients use the same fresh
wide key throughout one draw. The evaluator starts
with the public coefficient accumulator
$F(X)=1+X+⋯+X^{N-1}$. Rotating by negative phase cell a
makes its constant coefficient +1 in the first
half and −1 in the second. CMux selects the
negative rotations under encrypted source bits.
A nonzero mask on an encrypted zero bit controls
the selector. All 16,384 clear LUT coefficients
are correct on every native trial.

The normalized full trace and disjoint selectors place
the bits into query-major slots 178, 226, 1 and 49 with
all other slots zero. Q1 passes every output and stage
gate on both fresh wide keys with two primes at issuance.
The Q0 lookup coefficients pass and its first observed
failure is the normalized trace. All trace slots and
all final packed slots mismatch on both Q0 draws. The
experiment does not establish a distributional noise
bound or a usable six-level value continuation.

| Prefix | Issued bank for four bits and 14 trace keys | Full 687-bit bank forecast with ingress and trace | Sparse return |
| --- | ---: | ---: | --- |
| Q0 | 11,536,672 B | 731,779,152 B | Trace fails |
| Q1 | 34,607,808 B | 2,187,358,096 B | Passes both draws |

The key forecast multiplies each measured serialization
size and charges the fixed trace bank plus 3,933,936 B
measured ingress. No fully populated bank was issued.
The forecasts leave out the nonlinear value tail and
already exceed 64,493,158 B. One-of-three CMux grouping
can reduce external products to 229 per blind rotation
with the same three payload keys per block. It cannot
remove these stored entries from the declared bank.

## A collision at each dyadic grid

A fixed-secret witness varies legal list entries among
35 occupied blocks at the actual 32,768-cell grid. For
17 pairs use reduced remainder choices (7,9) in the
first input and (8,8) in the second. The total remainder
stays fixed and each pair loses one rounded cell.
The final term moves from 208 to 209, restoring exactly
17 rounded cells, with an even quotient shift to reach
the second actual phase guard. The true bits differ.
The rounded sum is 32,766 on both cases. The replay
verifies related fixed-secret examples at grids from
1,024 through 262,144, with at most 137 selected blocks.
The raw public coefficient lists can differ. The claim
concerns the fixed LUT of their summed cells.

A separate witness fixes the entire public input. Use
182 blocks with a positive and a negative choice,
in reduced remainder units. The positive list repeats
(383,385) 90 times, then adds 256 and 241. A final block
offers quotient −3014 or −893. Opposite selected
signs give aligned phases −1 and +1 with disjoint F62
gain bands for head 1. With step 256, 128, 64, 32, 16,
8, 4 or 2, the paired terms round with opposite errors.
The term 256 rounds exactly, while the term 241
contributes a rounding correction of −1 in aligned
word units. Negating it contributes +1. Both sums
therefore equal zero after rounding. The same public
body and coefficient list mean that choosing an offset
or table using only those public data leaves the
collision intact. At 1,024 cells the two B190 sparse
alternatives can be offered as two choices of each
public block. Their chosen tuples are identical.

The true model address still separates the two legal
phases. They can occupy the same public head with
hidden token identities. This refutes the fixed
summed-cell path with nearest-even component handling.
It does not cover transforms that keep carries or
other protected state. An exact grid has 524,288 cells.
The field is fully split only through degree 65,536.
Even granting a larger receiver, one limb and no
auxiliary prime, the declared unseeded RGSW bank at
degree 262,144 requires 5,762,973,696 coefficient bytes.
Smaller plaintext factors or different keys need a
new output contract, security and cost assessment.

## Reproduction

The archived native driver at worker `6999d66` ran
on macOS ARM64 with Go 1.25.2 and pinned Lattigo 6.2.0.
It used a shared two-CPU reservation for correctness.
The receipt hashes the driver and worker binary.

~~~sh
mkdir -p .check/b191
export GOMAXPROCS=2 GOMEMLIMIT=4000MiB GOGC=100
export MOLLU_B191_RECEIPT="$PWD/.check/b191/native-fresh.json"
python3 tools/research_resources.py run --owner b191-run --kind experiment \
  --cpu 2 --ram-mib 6144 --scratch-mib 1024 --wait-seconds 60 -- \
  go -C experiments/quantized test -p=2 -count=1 -v -run '^TestBatch191WideFieldBit$'
python3 -B -m experiments.wide_field_bit |
  diff - benchmarks/batch-191-wide-field-bit-replay.json
~~~
