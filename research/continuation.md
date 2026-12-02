# Resume Mollu after Batch 015

Batch 015 completed the encrypted full-pipeline implementation, two
full four-draw campaigns, layout selection and the independently
checked lowering theorem. Both campaigns passed ciphertext and
deployment gates. Their CPU windows overlapped other work and yield
diagnostic timing only. The key manifests establish a fixed-prefix
storage penalty even before considering timed performance.
[Batch 015 decisions](decisions/batch-015.md) · [Independent review](reviews/batch-015-independent.md)

## Resume first

1. Run the frozen protocol from `5e477b65fdaf2046b27feca81e8e19a42e4f8131`
   with four fresh key draws and the selected indexed 14-row layout.
   Wait for exclusive local CPU access and keep the observer active.
   Check the new artifact and observer together. This is the remaining
   performance gate.
2. With the same usable output contract, a subsequent bounded crossed
   check can give both arms the same realized one-P return to see
   whether the complete grouped Trace comparison survives that
   simplification. It cannot directly estimate the causal return
   delta against a different key block.
3. Test a schedule that uses the retained native +128 key for the
   first Trace step and six exact grouped keys for the other steps.
   The suffix uses the native key already, and this avoids loading its
   133 MiB grouped counterpart. Under the current full-prefix data
   contract the predicted coefficient delta is −119.5 MiB relative to
   native with the asymmetric return. Check the sequential phase,
   whole-workload latency, and earlier-error propagation. This is a
   distinct intervention from per-consumer prefix capping.

~~~sh
# From the pinned Go tree while the other local jobs are idle.
cd experiments/ckks
GOMAXPROCS=2 GOMEMLIMIT=6800MiB MOLLU_PIPELINE_MODE=confirmation \
  MOLLU_PIPELINE_LAYOUT=indexed MOLLU_PIPELINE_REPORT=/tmp/batch015-new.json \
  python3 /path/to/mollu/experiments/observe_cpu_window.py /tmp/batch015-window.json \
  go test -p=2 -timeout=10m -run '^TestMinimalPipelineCampaign$' -count=1 -v .
# From the repository root, after the new run.
cd ../..
python3 experiments/replay_batch015_review.py --campaign /tmp/batch015-new.json \
  --window /tmp/batch015-window.json
~~~
[Exact experiment](batches/015-full-pipeline.md) · [Manifest and theory](constructions/minimal-refresh-pipeline.md)

## Boundaries to close

| Dimension | Remaining obligation |
| --- | --- |
| Precision | Certify complex domains and mode bounds with separate encoding, switch, rescale, EvalMod and prior error. Sampled selections stay outside the certified catalog. |
| Security | Estimate the exact ordinary dense fixed-weight and sparse exposures, then analyze the actual joint related-key graph including the bridge cycle and all published P-bases. |
| Runtime and memory | Complete a timing-isolated repeat of the frozen full deployment comparison. The dependency manifests already resolve the full-prefix key payload restriction. A pinned KLSS smoke test passed at its own parameters. |
| Implementation correspondence | Prove the mapping from runtime residue arrays, selected CRT groups, bit representations and rounding to Lean. Existing phase and quotient-coefficient witnesses and Go equality tests supply narrower evidence. |
| Workload | Keep encrypted projections and contractions separate from full attention and token selection. Add a matched rectangular CKKS/GL comparison with conversion and cache continuation. TFHEpp has an open, pinned CPU path for a small GL starting point. |
| Cross-basis planning | Preserve key identities, active Q/P, declared error state, cached decomposition provenance and live buffers before intermediate dominance pruning. Compare calibrated costs against held-out runs. |
