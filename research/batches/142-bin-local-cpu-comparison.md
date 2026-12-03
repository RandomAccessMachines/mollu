# Batch 142 · Compare the composed BGV terminal cut with paired CKKS

Freeze after the exact direct and composed B141 pilots.
Use four independent paired key blocks on Apple Silicon.
The order is CKKS/BGV, BGV/CKKS, CKKS/BGV, BGV/CKKS.
Use one repeated B132 warmup and one occupied B132 packet
of 32 distinct queries in each arm. Leave the B137 control
unchanged. The BGV arm uses the B141 wide-switch basis and
only the composed bank, with the B140 signed mask and all
output slots preserved. Regenerate keys in each block and
retain every block, including an accuracy failure.

Time issuer preparation, online evaluation and reusable
key preparation separately from wire and trusted release
checks. Online timing starts with the encrypted operands
prepared and ends with the level-zero result. Report wall
and process CPU time and allocation churn. Neither arm's
timed interval includes key provisioning, model
preprocessing, serialization, trusted validation or the
warmup. The warmup uses diagnostic stage checks for BGV.
The timed BGV result must equal the independent integer
projection in every slot, with the same scalar error gate
as CKKS. No error or output slots may be discarded.

Report a scoped diagnostic speed gain only if every
packet and warmup passes, BGV is faster in every block,
and the median paired CPU ratio is at most `0.95`. Report
native wire for one packet and break-even packet count
per key bank. The CKKS control uses a different Q/P
product and a different packing. Recreating either
prepared packet from encrypted upstream states and
equivalent security are open. A diagnostic speedup and
finite amortization saving concern this terminal cut.

[B141 arithmetic](141-bin-local-key-switch-margin.md) ·
[B137 paired-complex control](137-complex-panel-control.md)
