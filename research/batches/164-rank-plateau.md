# Batch 164 · Higher-rank two-token factors on the same packing plateau

Freeze on 2026-12-03 KST while `7d07bcc` was checked out, following
the independent review through that revision. Integration follows
`9bc9357`, which preserves the B086 source and receipt. Those stay
fixed. Reevaluate its rank-128 control and rank 224 and 255 from the
pinned checkpoint using the same RoPE/GQA model, balanced truncated
SVD, all `512²` ordered pairs and all 64 projected residual features.
Apply the public projection after computing the head-context error.
Record each maximum, RMS and worst coordinate. Check the reported
review decisions and agree on maximum errors within `5e-12`, covering
the historical reconstruction's observed numerical differences rather
than relaxing the `1/2000` feature gate. Derive each eligible scale from
B086's exact rational rounded-factor bound and its actual remaining
budget. Retain the exponents and the exact fraction. Actual numerical
error remains a binary64 finite-model observation.

Determine if an exact BGV deployment using the direct one-exponent
representation saves a primitive or avoids extra fields up to the
normalization energy. Use an exact integer output at the largest
reference magnitude as a necessary lower bound on field width. Use
the existing CKKS base prime and a hypothetical 61-bit field limit
separately, and charge the same padded rank, logical client input
and projection for both. If the extra fields persist, stop that
branch. Keep any passing rank as a concrete prepared comparator.
Encrypted unary input selection, successor accuracy, latency, memory
and joint security require a new comparison. No encrypted timing is
part of this finite reproduction.

## Result

The new reconstruction forms each head-context error before applying
the public projection. All three maxima agree with the independent
review within `2e-15`. The mathematical model and vocabulary are public.
This is a fixed-checkpoint finite-model result at two token positions.

| Rank | Maximum error over 16,777,216 features | Ideal exponents | Error plus ideal quantization bound | Nonnegative energy envelope, fields at B082 `Q0` |
| ---: | ---: | --- | ---: | ---: |
| 128 | 0.00486410292249 | Ineligible | Ineligible | Ineligible |
| 224 | 0.000278483176864 | `(20,20,23)` | 0.000487978549489 | 4 |
| 255 | 0.0000190267670913 | `(19,19,22)` | 0.000438395014549 | 3 |

Each arm reserves 256 blocks including the unary value, uses 16,384
CKKS slots at degree 32,768 and retains eight rank-fold rotations.
The larger rank leaves room for finer model fidelity at a lower total
fixed-point exponent. With the B082 base prime, it reduces the
modeled upper provisioning for the nonnegative energy from four
fields to three. The exact rank-255 residual witness is
`1,945,435,055,445,681,280`. Its energy is
`13,799,459,677,084,134,460,163,693,307,095,720,564`. Twice the
residual exceeds `2^61`, and the nonnegative energy exceeds `2^122`.
The same inequalities hold for rank 224. Thus the realized witness
already forces two independent fields at the signed residual and
three at the nonnegative energy, even with the hypothetical 61-bit
limit. These exact capacity checks concern this direct fixed-point
representation. The finite binary64 approximation error contributes
separately from the exact rational ideal-quantization bound.

Keep rank 255 as a prepared comparison. The unchanged multi-field
BGV continuation shows no structural advantage over running the
same client-prepared factors in complex CKKS. No encrypted rank trial
or inference claim is justified by this result. Alternative
requantization and unary selection from an encrypted token would
each need a priced mechanism. The existing protected packed gain
remains the closest next experiment for a complete encrypted lineage.
[B086 scope](086-two-private-token-rank.md) ·
[Independent review](../reviews/batch-164-independent.md) ·
[Raw receipt](../../benchmarks/batch-164-rank-plateau.json)

The full scan ran on macOS arm64 with Python 3.12.10, NumPy 2.3.5,
and one worker per numerical library. The checkpoint is read-only.
`--verify` checks the archived decisions and exact integer capacities.
It does not rerun the SVD or require the checkpoint.

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -B -m experiments.stories_rank_plateau \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_rank_plateau --verify benchmarks/batch-164-rank-plateau.json
```

The macOS `tools/verify.sh` gate passed after adding the receipt
check. The independent nanoda run for B158–163 covered the same
Lean sources and theorem targets. B164 adds a numerical experiment.
