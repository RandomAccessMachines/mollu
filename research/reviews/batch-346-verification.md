# B346 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed on clean
source `caa2bcec15aee7be976aee3828fa6162866dbfb9`. The integrated
history retains measured source `59dfed578293e6400acfe2fd98b57998855815e6`
as an ancestor. The merged test and observer code agree with that
source. The gate used Apple M1 Max macOS 27.2.1 ARM64, Lean 4.29.1,
Go 1.25.2, Lattigo 6.2.0 and Python 3.12.10 under lease
`999001f2-6aec-43b8-8338-beb9dc56c5aa`.

The archive digests passed and the bound CPU pilot summary reproduced
byte for byte. The integrated Go qualification exercised fresh key
material, all declared chain checkpoints and the existing native slab
controls. The verification gate passed 121 Python tests, both Go
packages, Lean replay, the theorem-interface and axiom checks, and
Nanoda checking of 34,855 declarations. Fresh untimed correctness
checks and archive replay supplied this gate's evidence. [Pilot and
reproduction](../batches/346-cpu-switch-chain.md) ·
[Independent timing review](batch-346-independent.md)

Both default Go test executables were separately cross-compiled from
the integrated source and executed in the existing local Ubuntu 24.04
ARM64 container under lease `8f1ec3d8-894e-4d67-98bc-20e5ec8bfc96`.
Their exact SHA-256 values are
`4645fa96c820a5fc09133c78cbfea727a072e177b428a5f8b35075e731a415e3`
for CKKS and
`3d45b9c0678dc94e715c4e7d5f58f8a24107eb2a039a515a892a92f945e53f06`
for quantized. The local Linux execution covers Go. The full Lean
and Nanoda gate above ran on macOS. Hosted verification has a separate
run and conclusion.

Local log SHA-256 values under `.check/b346-final/` are
`1bbdfaf0b49cd90c4aa40de67f56954fd413f74502953503b867d02ff797bfe5`
for `verify.log` and
`0df02aeb9fcb92fb9d2bb1d058f179300783da73fc8267c3ca94b0c1b3a65419`
for `nanoda.log`. [Research decision](../decisions/batch-346.md)
