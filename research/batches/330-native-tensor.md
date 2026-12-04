# B330 native invariant tensor fails before the first head fold

The ordinary BGV path correctly produced and relinearized every first tensor and passed the first panel fold in both fresh key draws. Its next native row fold failed. Both scale-invariant paths failed earlier, at the first degree-two tensor. Neither fold order recovered the declared F40 output. Close this stock tensor-mode substitution at the fixed basis. [Frozen protocol](330-native-tensor-spec.md) · [Native test](../../experiments/quantized/stories_b330_native_tensor_test.go) · [Raw receipt](../../benchmarks/batch-330-native-tensor.json)

| First → second tensor | First failure | Wrong coefficients, draws 0 / 1 | Wrong slots, each draw |
|---|---|---:|---:|
| Ordinary → ordinary | U row fold | 25 / 6 | 8,192 |
| Invariant → ordinary | U first tensor | 634 / 674 | 8,192 |
| Invariant → invariant | U first tensor | 634 / 674 | 8,192 |

The same gain and F13 difference ciphertexts, secret and evaluation bank are used across the three arms of each draw. All 14 issued ciphertexts per draw pass every lane comparison. The offsets have the corresponding first-product scale. The compared layout supplies B327's revised F24 release U and B328's owner-combined B=U−64V, with V quantized at F4/F13. Inputs are gain, difference and offset words. The F40 cross is evaluated as V times B. The historical F22 word release has a different contract.

Lattigo v6.2.0 actually selected multiplication-extension primes 2305843009213317121 and 2305843009213120513. The observed invariant scale factor is 5923860693454 modulo T. The actual Q1-to-Q0 drop multiplies the scale by 6628622450426. The fixed expanded diagnostic key bank has 7,079,958 binary bytes per arm and includes direct keys at Q1 for both fold orders. This is a shared diagnostic bank, with no deployment or peak memory comparison. The auxiliary multiplication-extension primes are arithmetic parameters.

The decoder is checked against exact lane words and independently reconstructed centered T-scaled coefficient phases. The separate Python audit recomputes passing digests and expected lanes of failure witnesses from the pinned factors. The standard row-fold observation does not distinguish input error propagation from fresh key-switch error. Every second-tensor observation receives an already-invalid parent. This probe cannot rank the second tensor methods on correct input, explain all error contributions, or reject other parameters or implementations. The cooperative CPU run was correctness-only. There are no timing or security-normalization conclusions. [Lattigo scale-invariant predecessor in Mollu](../../experiments/quantized/stories_b226_scaled_carry_test.go) · [Exact receipt audit](../../experiments/replay_b330_native_tensor.py)

Native source 52c63a2b3ef5efb5ceddf6117e2cd606eb500f08 was compiled and run on macOS 27.2.1 arm64 with Go1.25.2 and GOMAXPROCS=2. The harness passes because it captures the numerical failures and validates its metadata and diagnosis. The evaluation branches fail the arithmetic gate. A fresh native run uses new cryptographic randomness and need not reproduce every count or byte.

```sh
mkdir -p .check
python3.12 -B -S -m experiments.stories_b219_small_field_receiver --fixture > .check/b330-fixture.json
MOLLU_B330_SOURCE=$(git rev-parse HEAD) MOLLU_B330_FIXTURE="$PWD/.check/b330-fixture.json" MOLLU_B330_OUT="$PWD/.check/b330-reproduced.json" GOMAXPROCS=2 python3.12 -B tools/research_resources.py run --owner mollu-b330-reproduction --kind verification --cpu 2 --ram-mib 1536 --wait-seconds 90 -- go -C experiments/quantized test -count=1 -run '^TestStoriesB330NativeTensor$' -v
python3.12 -B -S -m experiments.replay_b330_native_tensor --receipt .check/b330-reproduced.json
```

Run the replay without `--receipt` to check the frozen archive and its
recorded first failures. The fresh mode checks the new receipt and reports
which complete schedules, if any, meet every stage gate in both draws.
