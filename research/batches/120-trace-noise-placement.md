# Batch 120 · Place precision in the early Trace folds

Frozen on 2026-12-03 KST after the Batch 119 run and before
issuing these keys. Batch 119 isolated a loss in the quotient
conversion despite an in-chart address and a passing fresh
redundant operand. A larger blind-rotation bank did not fix
it. Check whether key switching after the normalized input
dominates the local residual.

Keep the half-amplitude source, independent row encodings,
six quotient lanes, `9×5` quotient bank, `9×5` scheme switch,
guarded cubic and all-consumer gates from Batch 119. All three
server arms share the actual quotient accumulator before
coefficient division and Trace. Compare baseline `8×6`,
fine `3×16` throughout, and `3×16` only in the first five
folds. The last six folds of the staged arm use the original
`8×6` keys. Both key families retain 48 decomposition bits.
An early injected constant residual doubles at each remaining
fold. This weighting is exact for that coefficient in the
ring and establishes neither cancellation nor independence.

Include the fresh redundant arm for the same actual carry.
Use two fresh independent key draws, the ten Batch 119 probes,
and the disjoint warmup at `G=17`. Rotate first arm by probe and
draw. Measure the common quotient rotation separately and
time preparation and the complete guarded cubic separately.
With the identical accumulator, a trusted untimed diagnostic
extracts all six relevant constants before division and at
every Trace step. It records each centered local switch
residual and reassembles the resulting modular sum. Inspect
all output coefficients required by the earlier contract.
The stage error attribution excludes the shared square and
cube gates and the encrypted value consumer.

Any failed even coefficient, out-of-window address or
chart wrap rejects that arm's input contract. Inspect total
diagnostic time and resident key payload before promoting a
passing result. A sampler width change or fresh-noise law is
outside this intervention. The 2-adic constant-projection
factor and the cost of adapting the real value consumer
remain separate research questions.

## Outcome

The fresh redundant control passed the first and final
even-output checks on all 20 probes. All three converted
arms failed the even-output gate on every probe. Fine Trace
reduced the count of incorrect final even coefficients from
20,462 to 6,652, and recovered coefficient zero in 11 of 20
packets. Using fine keys in only the first five folds still
left 19,855 even mismatches. The full contract is required.

| Sampled coefficient-zero absolute residual, torus words | Original | Fine | Early fine |
| --- | ---: | ---: | ---: |
| Median before division, after shared quotient rotation | 47,863,044,012 | 47,863,044,012 | 47,863,044,012 |
| Maximum initial division correction | 6,144 | 6,144 | 6,144 |
| Median weighted Trace injection | 624,090,622,869 | 40,830,642,167.5 | 43,349,431,641 |
| Median after Trace | 618,957,829,721 | 66,890,721,978.5 | 69,739,290,762.5 |

All 360 retained lane diagnostics satisfy the exact modular
recurrence. Early precision lowers the median contribution
from Trace, but the remaining rotation, Trace and final
scheme switch still do not provide an admissible gadget. The
original, fine and early-fine server cuts measured 274.484,
291.170 and 281.892 ms diagnostic CPU per head, respectively,
including the main eight lookup rotations, the quotient
rotation and the prepared cubic. Their key unions were about
332.8, 336.4 and 334.4 MB. The fresh control's ready cubic
was 224.924 ms, with preparation paid by the issuer. None of
these server configs is promoted. Test a different value
representation before investing in more quotient rows.
[Raw](../../benchmarks/batch-120-trace-noise-raw.json) ·
[Replay](../../benchmarks/batch-120-trace-noise-replay.json)
