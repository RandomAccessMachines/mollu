# Verification of the integrated continuation work

The merged source starts from Mollu
`9d5ab731e92696afce53127517e492f8062ab7f9`. The independent worktree
commits are retained as parents or ancestors of the integration
merge. The execution receipts keep their original compiled leaf
hashes. B171, B172 and B175 use the frozen B171 successor source for
their historical replays. B174 binds its two superseded Go files to
the B174 snapshots. The checked bytes and all previous theorem
interfaces are preserved.

Local verification passed on Apple M1 Max, macOS 27.2.1 arm64,
Go 1.25.2, Python 3.12.10, NumPy 2.3.5, and Lean 4.29.1 with the
repository's Lake pins. `tools/verify.sh` passed the build, kernel
replay, axiom audit, theorem-interface check, exact and numerical
archive replays, 72 Python unit tests and both Go test modules.
`tools/check-independent.sh` passed with the pinned export and
Nanoda checker. Its output lists only propext, Quot.sound and
Classical.choice among the foundational axiom dependencies.
The three new theorem interfaces are the exact B174 index and
complex-plane identities. Native CKKS noise, secure key exposure
and application-level error bounds remain separate.

The native experiments executed separately under the reported
resource leases. B172 ran its frozen native screen and failed
its precision gate. B174 failed its shared-arm pilot and kept
the complete observation. B175 ran the actual encoder and
polynomial screen up to its rejection. B176 ran three fresh
same-key dot pairs with disjoint warmups. B177 ran a fresh pilot
and four fresh paired diagnostic blocks. The Prune team and
Mollu separately executed the pinned reduced-ring CSE fixture
on isolated local Prune archives. Default repository verification
replays the frozen evidence and compiles those Mollu drivers.
Hosted runs use the existing macOS and Ubuntu verification workflow.
The CI result for the exact published revision is tracked by the
remote workflow record. This local verification used CPU.
[Independent review and reproduction](batches-172-174-independent.md) ·
[Cross-project run](../handoffs/attention-successor.md#encrypted-two-output-control--reviewed)

```sh
export LEAN_NUM_THREADS=2
python3 tools/research_resources.py run --owner continuation-verification \
  --kind verification --cpu 3 --ram-mib 12288 --scratch-mib 256 -- \
  bash -euc 'tools/verify.sh && tools/check-independent.sh'
```
