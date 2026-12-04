# B344–B345 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed on
clean source `7afa90d031840f8f43b26eb6ce15855fc6cea050`.
The host was Apple M1 Max macOS 27.2.1 ARM64 with Lean 4.29.1,
Go 1.25.2, Lattigo 6.2.0 and Python 3.12.10. The cooperative
verification lease was `0812a191-d86a-4714-a930-dcf084b06551`.
The two optional local data archives were present.

The exact B344 primary replay and independent full-trace, physical
ownership and lowering checks passed. The B345 tests for complete
native rotations and stale descriptor rejection ran in the integrated
Go suite. The separately frozen eviction-coverage extension is the
passed fixture. The first coverage failure remains in the archive.
Both default Go packages, 118 Python tests, Lean theorem-interface and
axiom checks, and independent Nanoda checking of 34,855 declarations
passed. [Research decisions](../decisions/batches-344-345.md) ·
[Native review](batch-345-independent.md)

Both default Go test executables were also cross-compiled from the
integrated source with Go 1.25.2 and executed in the existing local
Ubuntu 24.04 ARM64 container. The lease for the actual Linux tests
was `f040fb8e-7a62-49b2-99ac-146958acb78c`. The CKKS and quantized
executable SHA-256 values were
`bd063a6dd124e3f7644ceb053567ce824b734c750d077a632ad0bc264d5ce8cf`
and `3d45b9c0678dc94e715c4e7d5f58f8a24107eb2a039a515a892a92f945e53f06`.
The full Lean and Nanoda gate ran on macOS. Hosted verification
and any performance campaigns have separate provenance.

Local log SHA-256 values under `.check/b344-b345-final/` are
`614855fa9a506ef81d4d58f13c7aa5531ba4fcf5b161c01774a53394322d1b27`
for `verify.log` and
`0df02aeb9fcb92fb9d2bb1d058f179300783da73fc8267c3ca94b0c1b3a65419`
for `nanoda.log`.
