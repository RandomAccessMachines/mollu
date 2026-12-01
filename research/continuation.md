# Resume Mollu after Batch 013

The audited starting main is `d9269d67f6cf5e9aab750b5476efd314dc5efcd9`.
Its hosted macOS configuration failed installing Lean with HTTP 618. The
matrix cancelled Linux. Later local results are in the verification record.
The updated registries point to the frozen statements and evidence.
[Hosted baseline](https://github.com/RandomAccessMachines/mollu/actions/runs/46715346391) · [Batch decisions](decisions/batches-010-013.md) · [Independent review](reviews/batches-010-012.md)

## Resume first

1. Run the small encrypted asymmetric regressions. Use the recorded
   128-slot projection and the p56+786433 hybrid. Last full measurements show
   that the low bridge and grouped return are viable on sampled inputs, and
   generic native two-P Trace is the first large-error stage.
2. Add one exact grouped rotation layer at a time to Trace. Compare the
   complete clear coefficient phase and complex slot leakage after each.
   Keep the low bridge, output scales, native suffix and projection fixed.
   Include same-key preaggregated one-56 return as the strong control.
3. If phase accuracy holds, benchmark fresh matched input blocks and
   independently generated deployment banks. Only then replace CtS, EvalMod
   relinearization and StC. Do not treat deployment-bank row payload as
   actual RSS. Maximum storage of the shared-basis kernel and whole-refresh
   measured process memory are separate observations.
4. Continue the broader [research tracks](agenda.md#discovery-tracks).
   Use a held-out application graph for shared-error analysis. Only resume
   mixed secret bases on a graph where established automorphism
   commutation and lazy relinearization do not already realize the same
   advantage. Coordinate model weight experiments through Prune FHE's
   separate registry.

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
