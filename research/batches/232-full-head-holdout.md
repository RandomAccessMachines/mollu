# Batch 232 · Full-vocabulary retained-pitch holdout

**The B231 degree reduction is rejected for the full Stories260K vocabulary.** None of its eight per-head degrees survives. Seven heads require the original degree of 16,384 among the tested degrees. Head 2 has conflicting requirements even at that degree, including with nearest-even nominal addresses. All addresses lie within the original centered range. The B231 result still applies to its original 32-query roster and separate warmup. [Frozen protocol](232-full-head-holdout-spec.md) · [Exact receipt](../../benchmarks/batch-232-full-head-holdout.json)

The oracle reconstructed 2,097,152 exact F40 gaps from separately quantized F20 query, previous-key and current-key vectors. Every operand and gap in the 33 B154 records matched. For each head, exact integer interval endpoints and a difference array produce the occupied address set. The guard is unchanged from B201, with radius `15507787/125829120` in gap units, equivalent to an integer discrepancy of at most `135509110510` F40 units. Each address uses the same B201 high/fine chart as B231. The nominal control removes the guard and uses nearest-even rounding at the same pitch. [B154 fixture](../../benchmarks/batch-154-projection-fixture.json) · [B231 experiment](231-retained-pitch-donor.md)

| Head | B231 degree | Guarded addresses | Nominal addresses | Least degree, guarded | Least degree, nominal |
|---:|---:|---:|---:|---:|---:|
| 0 | 8,192 | 10,767 | 7,098 | 16,384 | 16,384 |
| 1 | 4,096 | 11,179 | 7,128 | 16,384 | 16,384 |
| 2 | 16,384 | 18,515 | 13,348 | None through 16,384 | None through 16,384 |
| 3 | 8,192 | 12,638 | 7,635 | 16,384 | 16,384 |
| 4 | 8,192 | 11,849 | 8,036 | 16,384 | 16,384 |
| 5 | 8,192 | 8,953 | 5,891 | 16,384 | 16,384 |
| 6 | 8,192 | 10,709 | 7,338 | 16,384 | 16,384 |
| 7 | 8,192 | 10,230 | 7,065 | 16,384 | 16,384 |

Both the raw high/fine chart and each of the seven centered fields give these same least degrees. At degree 16,384 an antipodal pair forces opposite coefficient words. Head 2's first guarded conflict uses address −9,330 from tokens (259, 177) and +7,054 from (259, 413). Their required raw output pairs are `(−65536, 105)` and `(65536, −8924)`. After the negacyclic sign correction, their fine words differ by 8,819, which is nonzero modulo every field tested. The corresponding nominal conflict uses −9,268 from (259, 177) and +7,116 from (270, 415). Its normalized fine words differ by 7,788, also nonzero in all seven fields. All three token pairs are outside B154's original roster. The receipt names the first witness at each rejected degree and records its integer operands. [Exact receipt](../../benchmarks/batch-232-full-head-holdout.json)

The 46.875% modeled work reduction remains specific to B231's roster. This batch rejects the unchanged chart as a checkpoint-wide implementation candidate before native allocation. The full-degree failure is a signed alias even without upstream error. A common shift preserves the offending half-turn difference. A checkpoint-wide version retaining the exact chart and pitch needs a representation that distinguishes those inputs before it can pass the gate and proceed to a charged comparison with B168. This is a finite plaintext result for the declared chart and pitch. Encrypted correctness, wider-domain guard coverage, security and performance remain outside the evidence. [Deterministic oracle](../../experiments/retained_pitch_holdout.py)

### Post-holdout scalar budget check

The degree-8,192 guarded conflict for each head also rules out one scalar readout at that degree under the previous separated allowance `34262453/20132659200000` in gain units. For each normalized pair `(u,v)`, let `b=2^16u+v`. The two demanded gains differ by `|b₁−b₂|/2^33`, so a single scalar at the shared coefficient has maximum error at least `|b₁−b₂|/2^34`. Applying that calculation to the archived first conflict in each head gives a minimum of `78743/17179869184 ≈ 4.58345e−6` for head 6, above the allowance of about `1.70183e−6`. It reaches about `0.45113` for head 2. This supplemental calculation was made after observing the exact gate. Its scope is one readout at degree 8,192 under the separated scalar budget. Projection-aware approximations and approximate full-degree head-2 readouts require separate evidence. [B196 allowance](../../benchmarks/batch-196-shared-stochastic-mask.json) · [Archive witnesses](../../benchmarks/batch-232-full-head-holdout.json)

## Replay

From the repository root, set `MOLLU_CHECKPOINT` to the pinned Stories260K checkpoint, available at `../prune-fhe/build/session-v2/assets/stories260K.bin` in the shared workspace. The exact replay ran on macOS ARM64 with CPython 3.12.10 and NumPy 2.3.5 under the shared allocator.

```sh
python3.12 -B tools/research_resources.py run \
  --owner mollu-b232-holdout --kind experiment --cpu 1 --ram-mib 3072 \
  --scratch-mib 128 --wait-seconds 30 -- \
  env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --python 3.12.10 --with 'numpy==2.3.5' \
  python -B -m experiments.retained_pitch_holdout --checkpoint "$MOLLU_CHECKPOINT" --verify
```

The ordinary gate checks all 656 archived rejection witnesses
without the checkpoint. That command rederives the integer dots,
guard intervals, sign-adjusted aliases and separated error budget.
The full replay above also verifies the complete occupied address
sets and the surviving table assignments. [Portable witness check](../../experiments/replay_b232_holdout_witnesses.py) ·
[Independent checkpoint review](../reviews/batch-232-independent.md)
