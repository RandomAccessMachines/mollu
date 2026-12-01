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
python3 -m unittest discover -s experiments -v
(cd experiments/ckks && GOMAXPROCS=2 go test -count=1 ./...)
