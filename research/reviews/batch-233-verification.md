# Verification for Batch 233

The combined `tools/verify.sh` and `tools/check-independent.sh`
gate exited zero at
[b884cfe](https://github.com/RandomAccessMachines/mollu/commit/b884cfecca7cc8a13d85be01d13df90b06de58fc).
The local environment was Apple M1 Max macOS 27.2.1 ARM64 with
Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and NumPy 2.3.5.
The run checked both Go modules, 81 Python tests, the native
receipt replay, the previous theorem interfaces and the
declaration-level axiom inventory. Pinned Nanoda independently
checked 33,766 declarations without errors. Batch 233 leaves
the registered Lean interfaces intact. [Predecessor gate](batches-230-232-verification.md)

The native test executed separately at
[64c4ce0](https://github.com/RandomAccessMachines/mollu/commit/64c4ce0482f2ef8857e9d9bd83246fb8532ee880)
with the single-call overlay on macOS ARM64 and one fresh
key draw. It passed both carrier and selected chart guards.
The separate reviewer recomputed each signed chart error and
all recorded maxima. The ordinary gate validates the archived
draw and compiles the driver. The complete encrypted
B228 continuation is still open. [Native run and reproduction](../batches/233-native-block-rotor.md#reproduction) ·
[Independent review](batch-233-independent.md)

The overlay test also cross-compiled from `b884cfe` with
`GOOS=linux GOARCH=arm64 CGO_ENABLED=0` and
`go test -p=2 -mod=readonly -overlay "$overlay" -c`.
The statically linked AArch64 ELF has SHA-256
`4e0cac7151d076eb75b2826c62a9c9635307fa50d24f7e5f33beb24b0c2748ea`.
Local execution was on macOS. This verification includes
no eligible performance measurement.
