# Resume Mollu after Batch 014

Both hosted jobs passed for the starting snapshot `00bad59`. The new
local batch establishes the sampled failure mechanism and two useful
component optimizations. These preserve the distinction between whole
refresh deployment, conditional phase bounds and sampled precision.
[Starting hosted check](https://github.com/RandomAccessMachines/mollu/actions/runs/46729255812) · [Batch 014](decisions/batch-014.md)

## Resume first

1. Run the aggregate-only and controlled Trace small regressions. Use
   the exact posted Q/P bases, common 128-slot projection and measured
   two-cycle trajectory. The original nine-row partition is retained as
   the mechanism control rather than a qualifying runtime competitor.
2. Build minimal independently loaded workers with one aggregate return
   row in both arms. Use the best uniform 14-row grouped Trace and the
   strongest one-P native Trace control. Parameterize the suffix setup
   so it does not load unused native bridge or duplicate Trace keys.
3. Compare paired full online time and load/peak memory at the same
   declared output gate. Include the actual joint exposure before
   interpreting the different auxiliary basis and memory costs.
4. Keep stage-dependent planning conditional on the coefficient budget.
   Keep identity coordinates, the two-score direct contrast baseline
   and the generalized-basis implementation gate. The bounded
   `2e-4` check remains sampled and the certified catalog stays empty.
[Strong uniform sample](constructions/controlled-trace.md#follow-up-on-stage-choices) · [Independent review](reviews/batch-014-independent.md)

~~~sh
tools/verify.sh
tools/check-independent.sh
python3 -m experiments.prefix_campaign_analysis \
  benchmarks/batch-010-prefix35-confirmatory-m1-max.json \
  benchmarks/batch-010-prefix-ablation-m1-max.json
cd experiments/ckks
GOMAXPROCS=2 go test -count=1 -run '^TestAsymmetricRefresh' -v .
~~~

## Boundaries to close

| Dimension | Remaining obligation |
| --- | --- |
| Precision | Certify complex domains and mode bounds with separate encoding, switch, rescale, EvalMod and prior error. Sampled selections stay outside the certified catalog. |
| Security | Estimate the exact ordinary dense fixed-weight and sparse exposures, then analyze the actual joint related-key graph including the bridge cycle and all published P-bases. |
| Runtime and memory | Secure paired deployment comparison including key generation, selected residency and scratch, precision, full refresh and downstream. A pinned KLSS smoke test passed at its own parameters. |
| Implementation correspondence | Prove the mapping from runtime residue arrays, selected CRT groups, bit representations and rounding to Lean. Existing phase and quotient-coefficient witnesses and Go equality tests supply narrower evidence. |
| Workload | Keep encrypted projections and contractions separate from full attention and token selection. Add a matched rectangular CKKS/GL comparison with conversion and cache continuation. TFHEpp has an open, pinned CPU path for a small GL starting point. |
| Cross-basis planning | Preserve key identities, active Q/P, declared error state, cached decomposition provenance and live buffers before intermediate dominance pruning. Compare calibrated costs against held-out runs. |
