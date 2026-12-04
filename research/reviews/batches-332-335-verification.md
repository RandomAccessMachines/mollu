# B332–B335 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed on
clean integrated source `b0200c0cec0546526323ee476d781821812d16c0`.
The local host was Apple M1 Max macOS 27.2.1 ARM64, with Lean
4.29.1, Go 1.25.2, Lattigo v6.2.0 and Python 3.12.10. The
cooperative verification lease was `150c910d-dae1-469d-8f48-c00d4851f9b9`.

| Check | Result |
| --- | --- |
| B332–B334 arithmetic and packet replays | Exact receipt checks and independent final-constant witnesses passed. |
| Standalone B334 Lean check | `read_fold` uses `propext`. `lower_modEq` uses `propext` and `Quot.sound`. The accepted library and theorem interfaces preserve the existing axiom policy. |
| B335 actual external estimation | The separately scheduled macOS Sage 10.8 session ran all eight estimates. The integrated Python gate rechecked public bindings and receipt statuses. The independent review audited the sample projection and ran its small native ring check. |
| Python, Go and Nanoda | All 118 Python tests and both Go modules passed. Nanoda checked 34,855 accepted-library declarations without error. |

Local log SHA-256 values under `.check/b332-b335-final/` are
`e956ba0bbafc832d49009a11773768085ba5ca35c01788af43e0280354fc4ee6`
for `verify.log` and
`0df02aeb9fcb92fb9d2bb1d058f179300783da73fc8267c3ca94b0c1b3a65419`
for `nanoda.log`.
[Independent final-constant and Gram checks](batches-333-334-independent.md) ·
[Independent estimator audit](batch-335-independent.md) ·
[Decisions](../decisions/batches-332-335.md)
