#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source tools/lean-env.sh
mkdir -p .check

lake build
lake env leanchecker -v Mollu
lake env lean tools/Audit.lean > .check/axioms.json
python3 tools/check_registry.py
python3 tools/check_registry.py --theorems > .check/theorems.txt
{
  printf 'import Mollu\nset_option pp.funBinderTypes true\n'
  while IFS= read -r theorem; do printf '#check %s\n' "$theorem"; done < .check/theorems.txt
} > .check/Statements.lean
lake env lean .check/Statements.lean > .check/theorem-statements.txt
diff -u research/theorem-statements.txt .check/theorem-statements.txt
lake env lean --run experiments/Reference.lean > .check/reference.json
python3 -m experiments.finite --lean .check/reference.json > .check/exact.json
lake env lean --run experiments/ReferenceBatch002.lean > .check/reference002.json
python3 -m experiments.foundations --lean .check/reference002.json --reference-only > .check/exact002.json
python3 -m experiments.projected_product > .check/projected-product.json
python3 -m experiments.precision_replay benchmarks/batch-002-refresh-m1-max.json > .check/precision-modes.json
lake env lean --run experiments/PrecisionReplay.lean .check/precision-modes.json > .check/precision-lean.json
python3 -m experiments.precision_replay benchmarks/batch-002-refresh-m1-max.json --lean .check/precision-lean.json > .check/precision-replay.json
diff -u benchmarks/batch-002-precision-replay.json .check/precision-replay.json
python3 -m experiments.rns_partitions benchmarks/batch-002-refresh-m1-max.json \
  --aux 4398047232001 4398044938241 > .check/rns-partitions.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json > .check/rns-joint.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json \
  --lean-input > .check/rns-choices.json
lake env lean --run experiments/RNSPlanningReplay.lean .check/rns-choices.json > .check/rns-replayed.json
python3 -m experiments.rns_joint benchmarks/batch-002-refresh-m1-max.json \
  --check-replay .check/rns-replayed.json
lake env lean experiments/ReferenceBranchProjection.lean
python3 -m experiments.branch_projection > .check/branch-projection.json
diff -u benchmarks/batch-007-branch-projection.json .check/branch-projection.json
python3 -m unittest discover -s experiments -v
(cd experiments/ckks && GOMAXPROCS=2 go test -count=1 ./...)
