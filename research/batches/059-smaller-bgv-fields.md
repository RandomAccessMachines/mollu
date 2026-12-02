# Batch 059 split the exact program over three smaller fields

Frozen on 2026-12-03 KST after the degree-two tensor isolation
and before this pilot. Test whether splitting the same exact
integer numerator over three ~39-bit batching primes removes
the demonstrated wide-word tensor failure under the stronger
tight-packed CKKS wire budget. Retain the frozen program,
output centers, 32 query width, all 64 outputs and the first
held-out request. Keep `N=8192` and an independent ordinary
symmetric key per plaintext field. The difference from Batch
057 is the plaintext CRT basis and the supported Q/P profile.
[Exact width and prior model gate](../decisions/batch-055.md) · [Large-field fault isolation](058-wide-bgv-square-isolation.md)

Select the least largest prime of a distinct three-prime
batching set reaching the required centered width. Candidates
are on the order-16384 grid and must admit all public inverses.
Start at the cube-root lower bound and for each candidate use
its two largest eligible predecessors. Freeze fields
`303198896129`, `303198994433`, and `303199191041`. Their
product strictly exceeds `27872944611470220518644996847955385`.

Use the same widest q0 as Batch 057, two smaller Q limbs with
log-size requests 39 and one P limb with size request 60.
This is a three-limb scale-invariant multiplication profile.
The BGV evaluator keeps all three Q limbs through the down map.
If it passes, apply the same terminal one- or two-limb rescale
diagnostic as Batch 057. Select this profile because a one-limb
return fits the ideal tight coefficient budget on the fastest
matched CKKS control. The stock scale-invariant path and the
pinned batching and NTT words must instantiate the same four
arithmetic products. This is a single feasibility pilot. It is
outside the Batch 057 sampled comparisons.
[BGV and BFV tradeoffs](https://eprint.iacr.org/2021/204) · [Matched CKKS transport context](../decisions/batch-056.md)

Run the pipeline once per field. Check every stage against
exact field arithmetic and independently reconstruct the
centered CRT reference on every released coordinate. Record
both unsigned native serialization geometry and a strict
coefficient bit floor. A candidate that fails exactness at any
stage is rejected before runtime measurement. Record the
first divergence instead of changing the T, Q or P tables or
thinning the request. A positive result would require fresh
keys and complete output qualification before a paired timing.
