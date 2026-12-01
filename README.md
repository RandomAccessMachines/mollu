# Mollu

Mollu is a Lean 4 laboratory for discovering and falsifying homomorphic computation algorithms. It pairs mathematical specifications with exact finite models and encrypted CPU experiments.

## Batch 001

| Candidate | Result |
| --- | --- |
| Refresh-boundary fusion | Exact cyclic support and rotation bounds in Lean. With 128 complex slots, aligned fusion removed one rescale and reduced suffix rotations from 5 to 4. A support-expanding workload raised rotations from 10 to 22. [Manuscript](research/fusion.md) |
| Matrix-native arithmetic | Ordinary coefficient convolution evaluates multiplicatively for all operands exactly when the matrix secret is central. A separate Lean lemma connects Gentry–Lee’s constant-coefficient contraction to ordinary matrix multiplication. [Manuscript](research/matrix.md) |
| Precision selection | Verified error-envelope composition, guarded feasibility, and least-cost selection for a finite public catalog. [Manuscript](research/precision.md) |
| Evaluation-key masks | Reused masks expose a bounded gadget payload. Lean verifies 17/18 distinguishing success in the specified finite game. [Manuscript](research/shared-mask.md) |
| Public BSGS origins | Rebasing the two rotation groups can use a preexisting key set. On the exact 16-slot example, four rotations and two new keys became three rotations and zero new keys. [Manuscript](research/rebased-bsgs.md) |

The CKKS experiment uses an unestimated reduced-size profile with matched parameters for both paths. Its results cover the local workload. The corresponding security, complex error bound and executable refinement are open. [Candidate registry](research/candidates.json)

## Run locally

Use Elan, Git, Python 3.10 or newer and Go 1.25.2. The pinned Lean version and Mathlib revisions are loaded by Lake. The mathematical library and exact runner use Lean and Mathlib. The encrypted comparison is a separate pinned Go module.

```sh
tools/cache.sh
tools/verify.sh
```

`tools/cache.sh` fetches Mathlib artifacts for the imported modules. Lake otherwise builds the same pinned dependencies from source. Later verification runs reuse existing object files. Verification checks the library with the bundled Lean kernel replay, generates the axiom inventory, compares the current theorem signatures with the [reviewed snapshot](research/theorem-statements.txt), checks exact references, and runs the CPU CKKS fixture. See `.check/axioms.json` for the declaration-level axiom inventory.

A standalone Rust checker is available as an additional check with a Rust and Cargo installation. It builds the pinned exporter and checker inside the ignored `.tools/checkers` directory and exports the accepted declarations and their dependencies. The ordinary Lake build stays independent of those tools.

```sh
tools/check-independent.sh
```

To inspect module dependencies, run `lake env lean --deps Mollu/Diagonal.lean`. After the independent check, the emitted `.check/theorems.ndjson` contains the dependency closure of the registered proofs. Selected theorem dependencies can also be queried with `#print axioms Mollu.Diagonal.apply_compose` in Lean.

## Reproduce the CPU evidence

Run from the project root.

```sh
(cd experiments/ckks && GOMAXPROCS=2 go test -v -count=10 ./...)
(cd experiments/ckks && GOMAXPROCS=2 go test -run '^$' -bench '^BenchmarkTransformRefresh$' -benchtime=350ms -count=7 -cpu=1 -benchmem)
python3 -m experiments.finite
```

The saved timing samples, parameter primes, error observations and analysis are in [benchmarks](benchmarks/README.md). The [frozen targets](research/batch-001-spec.md), [assumptions](research/assumptions.json), [baseline map](research/baselines.md), [literature](research/literature.md), [counterexamples](research/rejected/batch-001.md), [independent review](research/reviews/batch-001.md), and [next batch](research/agenda.md) preserve the research decisions. [Verification record](research/reviews/batch-001-verification.md), [Tooling survey](research/tooling.md)
