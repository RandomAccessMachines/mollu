# Batch 062 independent review

Both locked integer quartics fail the 15% held-out worst-row error
gate. The compensated arm fits the two-field capacity with substantial
room, so its decisive failure is model fidelity. The uncoupled arm
also exceeds the declared capacity. These results support stopping
both arms before setting ciphertext parameters or timing them.
[Frozen screen](../batches/062-output-aware-int-quartic.md) ·
[Archived result](../../benchmarks/batch-062-stories-ffn-output-quartic.json)

## Independent capacity and worst-row replay

I enumerated descending integers congruent to 1 modulo 16,384 below
2^36, checking primality by integer trial division. The first two
primes are 68,719,230,977 and 68,718,428,161. Their product is exactly
4,722,277,537,172,140,343,297. Both are coprime to 12 and to the
output divisors in the two locked programs. Their product is the
maximum over distinct pairs in the declared geometry.

I compared the signed coefficient, fixed-divisor and center arrays in
the original joint lock and regenerated lock. The arrays agree and
their program digests equal the committed receipt. Using nearest-even
input and weight rounding and Python integers, I separately evaluated
the four width witnesses. The recorded centers and divisors yielded
all four exact signed representatives. The compensated witnesses are
inside the two-prime centered interval. Both uncoupled witnesses
wrap under that interval.

I also computed all 64 outputs independently on each arm's recorded
worst held-out row and calculated the relative Euclidean residual
against the earlier fixture's FP64 model reference. The results agree
with the receipt. Row indices start at zero within the held-out split.
[Fixture provenance](../decisions/batch-054.md#replay) ·
[Published scorer](../../experiments/stories_ffn_output_quartic.py)

| Arm | Exact combined centered width | Fraction of two-field capacity | Held-out aggregate error | Worst row and relative error |
| --- | ---: | ---: | ---: | ---: |
| Uncoupled | 12,533,137,204,936,666,622,381 | 2.65405 | 3.7114% | 81, 48.9242% |
| Compensated | 1,589,948,327,870,018,682,975 | 0.33669 | 4.7002% | 209, 56.8904% |

The numerator implementation matches the specified integer-valued basis.
For any signed integer g, one of g−1, g and g+1 supplies the factor 3.
An even g supplies the factor 4 through its square. For odd g both
neighbors are even. The product is therefore divisible by 12. For the
scalar gate on the lattice of multiples of the gate-weight GCD, the
first five evaluations generate the same integer divisibility condition
as the first five finite differences. Newton expansion by integer
binomial coefficients gives a sufficient fixed divisor at every
integer lattice point. The output-content GCD is consequently a valid
divisor of the realized numerator. It can leave additional reductions
from the joint input and output structure unexplored.

## Scope of the negative result

The unchanged quantized maps with true SiLU pass both fidelity gates.
Their worst rows have 12.6192% and 13.3315% error. The unrounded
uncoupled quartic already reaches 48.7414% worst-row error. This limits
an explanation based on integer rounding alone for that arm.
The compensated result tests the specific bounded code selection and
lower-coefficient refit. The calibration solve, four coordinate sweeps
and finite scale/denominator roster leave other quartic coefficients,
fit objectives and representations open. The observed held-out error
refutes the two frozen fits. The capacity comparison uses the
declared modulus bound, packing order, fixed centers and chosen
integer outputs. Homomorphic feasibility, deployment cost and
cryptographic security remain untested.

## Reproduction

The public calibration code only reads the original calibration
capture and applies its first-split selector. The held-out evaluation
checks the separate capture and weight digests. The original calibration
and joint-lock file hashes agree with the archived freeze identifiers.
The selected programs survived the later exact digest checks.
I ran the small arithmetic self-test and the complete locked
held-out scorer against the committed receipt on Python 3.12.10 and
NumPy 2.3.2 with one numerical-library thread. Both passed. This
replay used the retained lock and skipped the numerical calibration solve.
The checked scorer source SHA-256 is
`83038b833c34341f7a117ebacd5262e1d8325d0bc4a48eb7535adaca7b33f96c`
and the archived receipt SHA-256 is
`a32fe3603d69c69c06dec5ed3a08695fc43c704dcca539943c56bf7ed340d47c`.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -m experiments.stories_ffn_output_quartic self-test
python3 -m experiments.stories_ffn_output_quartic evaluate \
  .check/low-width-ffn/replay-calibration.json \
  .check/b054/fresh/stories260k-ffn-trace.json \
  --check benchmarks/batch-062-stories-ffn-output-quartic.json
```

The retained lock and captures provide a working local replay. The
receipt contains program digests and witnesses. At review time a
checkout without the retained lock needed the calibration command
before it could run the scorer. Exact
regeneration of the lock across numerical-library implementations
remains unverified. The pinned replay checks the integer programs
exactly and uses tolerance only for numerical metrics.

Integration retained the normalized replay lock in the repository.
The replay now skips refitting when the matching held-out capture is
available. The original calibration evidence and checks remain valid.
[Published lock and replay](../batches/062-output-aware-int-quartic.md#replay)
