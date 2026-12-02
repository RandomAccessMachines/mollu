# Batch 038 distinguish table centering from the zero-exponent path

Frozen 2026-12-03 KST, after Batch 037. Use the same archived
3-bit identity refresh and ordinary MOSFHET full-torus input
issuance. Within each of two key sets, run the same realized
ciphertext and complete key objects in four arms. Compare stock
lookup versus centered cells, with and without an explicit
identity copy when the initial rotation exponent is zero.
Neither change modifies a cryptographic parameter or the target
function. Prevent fresh randomness between these arms.

At `N=2048`, let `W=2N/8`. Upstream shifts new accumulators
by `N/8`, a half-cell. The archived `round` test table then gives
the intended identity for integer grid residuals `[1-W,0]`.
Using `floor` in the table instead moves the complete guaranteed
integer window to `[1-W/2,W/2]`. Predict every lookup directly
from the coefficient-domain quantized phase and compare it to
the backend. Report actual residual range, initial exponent-zero
count, input decoding, output differences, and actual agreement
with the ideal quantized lookup. One cause is supported when its
corresponding treatment removes the predicted discrepancies.
Record residual discrepancies. This experiment validates no
security claim, timing result, or subsequent activation.
[Mask isolation](037-batchboot-mask.md)

The frozen stock-window prediction above omitted the sign-boundary
cell. Exact replay supersedes it with `[1-W/2,0]` for the stock
identity across all its permitted nonnegative inputs. At word 0
and residual `-W/2`, the stock exponent is zero and its constant
decodes to `P/2` for `P=8` and `P=32`. The centered prediction
survives. [Corrected evidence](../decisions/batches-037-038.md)
