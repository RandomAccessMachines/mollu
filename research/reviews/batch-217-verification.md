# Verification for Batch 217

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at `ce6d6be790b7505c9083e39c37f3a17bef97d3b7` on Apple M1 Max with
macOS 27.2.1 ARM64, Go 1.25.2, Lean 4.29.1, CPython 3.12.10 and
NumPy 2.3.5. [Tested source](https://github.com/RandomAccessMachines/mollu/commit/ce6d6be790b7505c9083e39c37f3a17bef97d3b7)

The full gate replayed Lean and its existing theorem interfaces,
checked the axiom inventory, ran all 81 Python unit tests and both
Go suites, and reproduced the exact B217 archive. Pinned Nanoda
checked 33,757 declarations with no errors. B217 adds an analytic
decoding-interval argument and exact finite checks. The earlier
Lean results supply the stated coefficient and lowering interfaces.
[B217 exact replay](../batches/217-small-field-occupancy.md) ·
[Independent review](batch-217-independent.md) ·
[B214–216 verification](batches-214-216-verification.md)

A separate transparent native codec preflight instantiated all
seven fields and their proposed physical degrees. The unsigned
decoder reproduced all 16,384 or 8,192 coefficient positions as
applicable. The signed decoder filled the expected backend
plaintext-ring prefix of 32, 64 or 128 coordinates. This probe
checks the pinned implementation's plaintext convention using
the exact Q/P limbs. The next encrypted test still needs actual
gain, keys and output conversion. [Codec probe](../../experiments/quantized/testdata/b217_coefficient_codec.go)

```sh
GOMAXPROCS=2 go -C experiments/quantized run testdata/b217_coefficient_codec.go
python3.12 -B -m experiments.small_field_occupancy --verify
```

The two direct strided-LUT counterexamples in the continuation
were replayed with the pinned public guard. They concern a fixed
affine readout of the strided rotated state into canonical gain
phases. [Continuation and exact commands](../continuation.md)
