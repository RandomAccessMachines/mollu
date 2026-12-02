# Local verification for Batches 074–081

The complete `tools/verify.sh` passed on Apple M1 Max, Darwin ARM64
27.2.1, Go 1.25.2, Lean 4.29.1 and CPython 3.12.10 with NumPy 2.3.5.
The gate replays the Lean library, audits the theorem registry and
interfaces, runs the exact wrap witnesses, checks the published
qualification artifacts for Batches 075, 076 and 081, and executes
the Python and both Go suites. The interface diff introduces one
addressing lemma. Its checked dependency assumptions are `propext`
and `Quot.sound`. The archived numerics and boundary witness describe
the effective ring schedules at their stated scope.
[Repository gate](../../tools/verify.sh) · [New formal module](../../Mollu/QuotientDestination.lean) · [Exact witnesses](../../experiments/ReferenceQuotientDestination.lean)

The pinned `tools/check-independent.sh` also passed locally.
Nanoda checked 32,517 declarations in the proof dependency closure
with zero errors. [Independent checker](../../tools/check-independent.sh)

The opt-in local commands executed the refit and independent C
comparison, both initial failed full-layer profiles, the terminal
BGV and CKKS decoding comparison, the two-special-basis and adjusted
square-prime prefix probes, the W2 quotient, and the final full-layer
qualification. The prefix probes retain error observations for
every sampled input. The full-layer runner kept a separate set of
process- and source-bound receipts. These measurements establish
precision, addressed outputs or artifact sizes at the recorded
boundaries. Whole-layer timing remains open.
[Clear and initial backend review](batches-074-075-independent.md) · [Quotient and terminal comparison review](batch-079-independent.md) · [Prefix and full-layer review](batches-078-081-independent.md)
