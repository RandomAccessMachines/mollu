# Batch 036 signed activation fits a smaller torus profile

The 19-point signed activation on `[-9,9]` fits one 16-entry
negacyclic table. Lean proves that adjacent signed aliases are
compatible on `[-r,r]` exactly when the stride is at least `r+t`
for threshold `1 ≤ t ≤ r`. Two aliased points must lie on opposite
saturated plateaus. The integer minimum here is 11. Strides 8 and
10 conflict at -9 and its shifted alias. The oracle checked all
6,561 ternary inputs and 10,100 interval configurations. The
theorem concerns ideal lookup coordinates. Torus rounding, noise,
and related-key security require separate arguments.
[Frozen claim](../batches/036-signed-activation-fold.md) ·
[Lean proof](../../Mollu/SignedActivation.lean) ·
[Exact oracle](../../benchmarks/batch-036-signed-activation-exact.json)

## Two encrypted affine maps

Packed CKKS uses one shared degree-17 activation, four and three
rotations in its respective linear maps, and no client operation
between layers. The polynomial agrees exactly at the 19 clear
input points. Its final complex-error gate is 0.25 and ensures
nearest-integer recovery. TFHE outputs exact decoded signed
integers. Each TFHE layout passed 16 vectors in each of two key
draws. CKKS passed eight key draws per packing width, with maximum
complex errors 0.04265, 0.08545, and 0.12918 at widths 1, 8, and 16.
The encrypted fixture covers every reachable scalar at both
boundaries and 15 distinct final vectors. Independent review
identified that the original fixture had only two distinct final
vectors. The receipts rerun both backends on the revised set.
[TFHE receipt](../../benchmarks/batch-036-tfhe-macos-arm64.txt) ·
[CKKS receipt](../../benchmarks/batch-036-ckks-macos-arm64.txt)

| Profile | Serialized evaluation keys | Input + output bytes per batch | Queries per batch |
| --- | ---: | ---: | ---: |
| Folded TFHE Uint4 | 77,936,105 | 262,400 | 1 |
| Shifted or centered TFHE Uint5 | 95,325,385 | 262,400 | 1 |
| Packed CKKS | 27,530,102 | 918,220 | 1, 8, or 16 |

The folded path reduced the TFHE key bank by 18.24%. The two
Uint5 layouts share their realized bank. Uint4 and Uint5 differ
in small LWE dimension, block sampling, noise, and switching
base. The admission and output use the flattened GLWE secret
at dimension 2048. The logged `lwe_sigma` concerns the smaller
post-switch LWE. Evaluation keys expose the switch and
blind-rotation relationships. Cross-scheme security equivalence
and joint security are unresolved. Wire counts use actual
serialization. Heap and RSS were unmeasured.
[TFHE-go secret construction](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de4126d9745ec9d255f656ccb07cf8/tfhe/encryptor.go#L138-L157) ·
[TFHE-go bootstrap](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de4126d9745ec9d255f656ccb07cf8/tfhe/bootstrap.go#L27-L42)

The CKKS key bank is 50,406,003 bytes smaller than folded TFHE.
At one query per batch TFHE saves 655,820 I/O bytes per query.
Reusing one bank and serving only single-query batches moves
the combined wire break-even to 77 queries. At batch widths 8
and 16, CKKS also uses fewer I/O bytes per query. TFHE still
uses eight independent blind rotations per vector. Incidental
fixed-order online medians were 96.18 ms folded, 96.77 ms shifted,
and 96.84 ms centered. These are diagnostics. The CKKS receipt
times whole tests with setup and checks. There is no comparable
CKKS online timing in this experiment.

## Exact degree lower bound for the packed polynomial comparator

On the scalar grid, the best degree-at-most-16 uniform error is
`12/85`. The whole affine graph has a separate certificate.
Nine pairs of output coordinates cancel the even part of any
shared input polynomial. If the final error bound is `E`, each
half-difference bounds a triangular combination of odd residuals
in units of `E`. The dual weights
`w_j = 1 / (j * ∏_{k≠j}(j²-k²))` annihilate every odd power through
degree 15 on the nine positive inputs. The exact residual limits
give `E ≥ 20592/38039`, above 0.25, for any shared polynomial of
degree at most 16. Degree 17 attains zero clear error. The bound
does not address different per-slot polynomials or other circuits.
This certificate uses exact rational arithmetic and is separate
from the Lean stride theorem. [Witness replay](../../experiments/signed_activation.py)

Independent review checked the signed encodings, finite bounds,
affine maps and receipts. The smaller table is a workload
specialization of known negacyclic bootstrapping. It reduces key
bytes against the wider TFHE profile. It has no demonstrated
speed advantage and larger serialized cost at the tested packed
CKKS widths. Test a batched functional bootstrap for one dependent
layer before extending the model. Conversion costs remain open.
[Batched discrete CKKS](https://eprint.iacr.org/2024/1623) ·
[BatchBoot](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao)

On macOS ARM64, Lean 4.29.1 replay and the theorem interface
audit passed. The full gate passed 66 Python checks and both
Go modules under Go 1.25.2. Nanoda checked 32,087 declarations
using the allowed foundational axioms.

```sh
python3 -m experiments.signed_activation | diff - benchmarks/batch-036-signed-activation-exact.json
(cd experiments/quantized && GOMAXPROCS=1 go test -count=2 -v -run '^TestBatch036TorusActivation$')
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -count=8 -v -run '^TestBatch036SignedCKKS$')
tools/verify.sh
tools/check-independent.sh
```
