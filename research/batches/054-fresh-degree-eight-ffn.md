# Batch 054 fresh degree-eight feed-forward comparison

Frozen on 2026-12-03 KST at `b41113b` before capturing the new
held-out contexts. Reuse precisely the degree-eight Chebyshev
coefficient bytes exported by Batch 052 and assessed in the Batch
053 gate-only diagnostic. Keep its normalized gate coordinate
`t=W1x/5`, exact odd term and fixed public step `1/64`. Compute
the degree-nine antiderivative and the balanced real quadratic
factors from those same coefficients. Record the exact factor
recomposition bound and coefficient hashes.
[Degree-eight motivation](../decisions/batch-053.md)

The workload is the first Stories260K gated block with all three
public weight maps, input dimension 64 and hidden dimension 172.
The client supplies normalized real features. Require every arm
to return all 64 values before the residual. Use the original
5% aggregate and 15% worst-row gates on both the separated and
holomorphic references over the whole fresh cohort. Also report
the subset with feature bytes absent from all Batch 050–052
captures. Keep the domain checks `|t|≤1` and `|U|≤8`.
The old 0.003 scalar-mesh criterion governs the degree-ten
experiment. This separate experiment asks whether the original
output contract admits a cheaper degree-eight circuit.

## Frozen execution

Use four newly authored held-out contexts with 64 positions each.
Keep four original calibration contexts for reproduction and
select the same-size warmup from calibration features that are
absent from the fresh cohort. Freeze both the profile and prompts
before reading fresh outputs. A plain fidelity failure stops the
benchmark and retains its first failed gate.

Use the five unchanged Lattigo arms from Batch 053 and their
shortest supported input prefixes. The packed real split and
separate real controls retain eight ordered Q primes. The
packed real-factor control and both integrated paths use the
first seven. Use `N=16384`, `P=4503599627763713`, scale
`2^34` and width 32, with real release E as the primary
candidate. Require native degree-one encrypted output at
level zero and the existing backend correspondence gate
`5e-4`. First run correctness only. A failure closes this
configuration without further parameter tuning.

Before scoring the fresh data, add a stronger packed real
control F if it passes the same backend gate. Set S=t² and
R=S². The real branch evaluates
`U(a0+a1*t+a2*S+a4*R+R*(a6*S+a8*R))`. This uses four
ciphertext multiplications through depth four. Its public
scalar coefficients use a common working scale and the
down map accounts for that choice. Test it with the same
seven Q primes and preserve a failed qualification.

The frozen scale layout keeps raw `S²` while making a
rescaled copy R. Multiply the raw value by the sign of
`a8` and set the scale to `Scale(S²)/abs(a8)` before
adding the integer-aligned `a6*S`. Rescale that branch.
Add the lower terms into the unrescaled product `R*(a6*S+a8*R)`,
rescale, and finish with U. This uses five physical
activation rescales over four levels. Archive the
coefficient-rounding and down-map precision diagnostic
on old data and require the fresh encrypted gate.

With F use blocked order A B F C E D, D E C F B A,
C D B E A F, F A E B D C. If the fixed F profile misses the
gate, use the unchanged A B E C D, D C E B A, C D B E A,
A E B D C order for the original arms. Each arm processes two timed requests
per key, covering all 256 held-out rows, following one disjoint
warmup. Use the previously frozen timed boundaries with one
Go worker and GOGC=100. The primary comparison is E against
the fastest passing compatible real-output control. Report
E versus the same-seven-Q factored control separately even if
another arm is faster. Keep terminal release D separate.
Report the 5% paired target and each-key direction, observed
key, public operand and wire bytes, allocation, and exact
scope of any change. A shared window without a formal host
reservation stays diagnostic.

The targeted question is falsifiable by a model or encrypted
gate failure or a negligible same-workload material or latency
gain. The full goal of a cheaper and faster alternative to
CKKS across useful AI workloads remains broader than this test.
[Batch 053 runner and smallest-prefix rules](053-tuned-prefix-ffn.md)
