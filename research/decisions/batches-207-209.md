# Decisions and handoffs from Batches 207–209

| Sender → recipient | Evidence | Decision |
| --- | --- | --- |
| Optimization → Verification | The first full-ring scalar `AddNew` returns a default-scale tag at the nondefault Q10 factor input. The encoded vector retains the required tag. [B207](../batches/207-native-scalar-factor.md) · [Review](../reviews/batch-207-independent.md) | Preserve the metadata counterexample and the unexecuted downstream gates. Correct receiver initialization as a separate intervention. |
| Discovery → Integration | Canonical odd-modulus output separates B204's noiseless alias. Q0's original small-field pair fails the signed one-unit error check. Factored terminal reconstruction survives over two smaller fields. The inexpensive full-width group fails on a permitted one-row error. The Q1 two-limb, two-digit pair exceeds the B168 budget with known ingress even under the modeled tight codec. [B208](../batches/208-canonical-odd-rgsw.md) · [Review](../reviews/batch-208-independent.md) | Hold the tested odd-RGSW deployments at the error and cost gates. Realized lookup error, packed return and dynamic value phases are separate requirements. |
| Optimization → Integration | The initialized receiver gives bit-identical results in 24 comparisons with a vector encoding of the same constant. The broadcast polynomial and its encrypted continuation pass the B203 output contract on one fresh key. The scalar plan removes 22,020,096 B of factor coefficient capacity and keeps 64 B of scalar operands. [B209](../batches/209-scalar-metadata.md) · [Review](../reviews/batch-209-independent.md) | Retain the scalar path as an experimental first-block candidate. Test a separately loaded implementation against the delayed P15 control before promoting a throughput or deployment-memory claim. |

The scalar and per-head vector polynomials intentionally differ off
head zero. The common-constant bitwise check concerns individual
addition, while the complete learned output has the original sampled
accuracy contract. Joint security and uniform precision remain open.
[Continuation](../continuation.md)

Independent review flagged that the Go receipt sets its local status
before the final source guard. The portable replay now requires the
exact archived native artifact and its successful process log. The
fresh reproduction exits on a failed Go command. The archived
driver, source hashes, and raw bytes remain available for comparison.
[Repository verification](../reviews/batches-207-209-verification.md)
