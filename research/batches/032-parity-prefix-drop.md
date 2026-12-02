# Batch 032 reduce the prefixes of the packed parity path

Keep the Batch 031 trace release and short selectors. Compare
ordinary BGV rescaling after the first two reductions and after
all three reductions. The tensor products remain BFV-style.
Charge the actual Q-level drops and use the same exact released
quotient contract. The rescaling call must use the ordinary
evaluator since the invariant evaluator deliberately skips it.

At level j let `S_j=−Q_j mod T`. Division by the retired Q prime
takes `r*S_j` to `r*S_(j−1)`. Thus the same public recurrence
`r_next=2r²` applies when rescaling. Prepare centered selectors
at the actual shorter prefix and verify their exact ring lift.

Use four fresh draws per schedule. Accept a schedule into
timing only with full exactness and lower serialized input,
output and key totals than the existing CKKS control. Count
key bytes and ciphertext levels separately. These diagnostic
draws carry no claim about uniform error, security, or latency.
