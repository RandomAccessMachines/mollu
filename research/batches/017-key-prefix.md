# Batch 017 protocol · 2026-12-02

This is a new memory-focused experiment starting at `cb81a7d`.
Batch 016's full-prefix decision stays closed. Test whether retaining
only the largest Q prefix needed by each key's consumers reduces live
deployment storage and process high water, with identical encrypted
outputs for each pair of full and projected key banks.

## Intervention and stopping rule

For every expanded one-P native Galois or relinearization key, select
the largest declared caller Q level across all its consumers. Keep
the first cap+1 singleton rows, restrict their Q limbs to the same
ordered prefix, and retain P0 and both ciphertext components exactly.
Track the corresponding full parent key by identity and serialized
content hash. The issuer derives both from the same draw. The caps do
not change the evaluator's Q/P parameters, active caller levels,
normalization, input metadata, key orientations, or arithmetic path.
In particular native 15873 stays at level 16 in native and mixed Trace,
and EvalMod retains at least its starting level. Grouped keys, the
low bridge, and the aggregate return stay unchanged.

Start with a small encrypted regression checking every active Q
level for a suffix-only capped key, including a direct and a hoisted
evaluation path. Reject incompatible shapes and consumers above the
cap before running an evaluator. Reuse the small full-pipeline fixture
to verify both real cycles with identical projected ciphertext hashes.
Any mismatch or precision failure closes this construction for
diagnosis. All correctness evidence gathered during development is
separate from the full-ring deployment run.

Use `cap-one-p` with the existing N=32768, 128-slot workload and
two real refresh-and-projection cycles at output level 2, scale
2^31, and the 2e-4 maximum absolute complex-error gate. Use the
same indexed layout and a single shared realized one-P aggregate.
Record four arms in order A, B, C, D and then in reverse order for
the second independent draw:

| Arm | Trace | Key preparation |
| --- | --- | --- |
| A | Native | Full Q prefix |
| B | Native | Consumer-capped native keys |
| C | Mixed | Full Q prefix |
| D | Mixed | Same consumer-cap policy as B |

Two distinct timed inputs per draw share exact original encrypted
bytes across all arms. Use public waveform IDs `2000+10*draw+index`
with index zero reserved for one disjoint two-cycle warmup. Sample
private keys, masks, errors, and encryptions independently per draw.
Using two draws bounds the serial memory-heavy experiment and is
sufficient for the deterministic payload comparison. It gives
descriptive, rather than confirmatory, runtime distributions.
Use GOMAXPROCS=2, GOMEMLIMIT=6800MiB and GOGC=100 with the existing
launch receipt and process observer. Reserve the host against
project builds, experiments, calibration, security estimation and
verification. Permit one started full-ring attempt in this batch.
Archive the outcome and any exclusion instead of retuning on results.

## Primary and secondary decisions

The primary effect is useful if each capped arm preserves every
paired ciphertext output exactly, reduces loaded coefficient payload
by at least 10% against its own uncapped counterpart, and lowers
post-load heap and peak process RSS medians. Report serialized bytes,
post-load heap, RSS through online execution, load time, and issuer
preparation separately. Comparing B with D reveals the distinct
effect of mixed Trace under the same cap policy. Apply the prior 10%
payload threshold to this pair separately. The existing two-cycle
timer is secondary and uses its original boundaries. Report paired
differences by independent key draw and order when timing is eligible.
No untimed issuance improvement is assumed for the paired harness,
which derives caps from full parent rows.

The exact preregistered prediction is 3988→3188 MiB for native and
3868→3068 MiB for mixed, a saving of 800 MiB for each. Mixed saves
another 120 MiB versus capped native, which is below the 10% target.
This is an implementation hypothesis for fixed P0 and prefix-stable
gadget rows. Cryptographic security, uniform decoded precision, and
full refinement remain distinct. The known level-aware switching
literature adjusts active key dimensions and supports other
decompositions. This experiment fixes the decomposition and selects
the released prefix once per realized key. Joo et al. already remove
unused higher rotation-key levels in compiled inference and
bootstrapping. The new evidence concerns the consumer closure and
same-material deployment on this fixed pipeline. [Hwang, Seo, and Song,
§4.2–4.3](https://eprint.iacr.org/2023/1328) ·
[Joo et al., §5.3–5.4](https://doi.org/10.3390/s25144320)
