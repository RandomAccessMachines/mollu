# Batch 035 selective invariant tensoring loses exactness at the third reduction

Batch 034 lost exactness at its second reduction. Batch 035 changed
only Q1 in that chain to make the level-2 prefix product minus one
modulo T. The evaluator uses standard BGV tensoring at level 3,
invariant BFV tensoring at level 2, and either tensoring at level 1.
Both schedules use the same short centered selector and three real
BGV rescales. [Frozen experiment](../batches/035-mixed-tensoring.md) ·
[Exact prime plan](../../benchmarks/batch-035-parity-prime-plan.json)

| Tensoring at levels 3, 2, 1 | Exact first two reductions | Exact third reduction |
| --- | ---: | ---: |
| Standard, invariant, standard | 4/4 | 0/4 |
| Standard, invariant, invariant | 4/4 | 0/4 |

The first two decoded checkpoints passed at scale one. The third
checkpoint failed after the drop to level zero, before the terminal
row exchange. Independent replay recovered the third modular scale
of 32,767 or 65,534 from the standard or invariant product. These
observations reject both mixed schedules on the realized chain and
fixture. They do not identify a single source of noise or predict
what a different modulus budget would do.
[Encrypted failures on macOS ARM64](../../benchmarks/batch-035-hybrid-tensoring-macos-arm64.txt)

```sh
python3 -m experiments.parity_prime_plan --hybrid | diff - benchmarks/batch-035-parity-prime-plan.json
(cd experiments/ckks && MOLLU_BGV_SELECTOR_DIAGNOSTICS=1 GOMAXPROCS=2 \
  go test -p=2 -count=4 -v -run '^TestBatch035HybridTensoring$')
```

The exact replay is part of the verification gate. The opt-in Go
command reproduces the deliberately failing arms with fresh keys.
The exact invariant-only path remains a storage option. Its paired
CPU pilot was slower than the same-tag CKKS baseline. Shift the next
bounded experiment to maintaining enough integer information for a
second layer, with a refreshed activation as the alternative to the
consumed tag. [CPU comparison](batches-033-034.md) ·
[Continuation](../continuation.md)
