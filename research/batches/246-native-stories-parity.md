# Batch 246 · One parity reply preserves the trained encrypted residual

The native parity merge recovered every signed residual numerator on
the 32-query prepared Stories260K receiver in two fresh key draws.
The six packed replies consumed **788,340 B**, half the **1,576,680 B**
of the ordinary high and fine replies. One **262,256 B** Galois key
served all six field/panel paths. Including the original request and
both keys, the first transaction saved **526,084 B (5.89%)** versus
the same uncompressed BGV receiver. [Frozen contract](246-native-stories-parity-spec.md) ·
[Raw native receipt](../../benchmarks/batch-246-stories-parity-reply-raw.json) ·
[Independent review](../reviews/batch-246-independent.md)

| Native object bytes per draw | Ordinary B221 residual release | B246 parity release |
| --- | ---: | ---: |
| Prepared request and encrypted skip | 7,087,812 B | 7,087,812 B |
| Shared relinearization key | 262,240 B | 262,240 B |
| Shared parity key | 0 B | 262,256 B |
| Reply | 1,576,680 B | 788,340 B |
| First transaction and issued keys | 8,926,732 B | 8,400,648 B |

An overlay observes the native B219 fine output and high output
after adding the original encrypted skip, preserving both source
ciphertexts. On each field and panel the server shifts the fine
polynomial by `X^-1`, then computes `H+V−σ(H−V)`, where `V=X^-1 F`
and `σ(X)=-X`. It returns that degree-one ciphertext with genuine
modular scale two. After serializing and reopening the frame, the
native decoder divides by two in the plaintext field. The odd class
7 carries high-after-skip and even class 6 carries fine.
[Original encrypted operands and encrypted skip](221-split-residual.md) ·
[Overlay generator](../../experiments/b246_reply_overlay.py)

The Go runner checks the native automorphism increment and all
98,304 ambient packed coefficients across both draws. The largest
absolute switch increment was 7 versus the conditional bound 18.
The largest centered decoding argument was 205,892,892 versus the
conditional bound 6,395,492,348. Exact field recovery and signed CRT
matched the high and fine numerators on 2,048 residual features per
draw. Maximum real model error was `3.055078811e-4` under the `5e-4`
gate. The underlying B219 code also validates the native pre-skip
projection per field. Its implied signed CRT projection check was
reconstructed in independent replay with model error
`3.127031385e-4`. The packed frame releases the final residual.
[Deterministic summary](../../benchmarks/batch-246-stories-parity-reply-replay.json)

The pairing adds six Galois applications, six monomial products and
eighteen ciphertext additions or subtractions per draw. The native
code also builds a monomial NTT and evaluator per field/panel arm.
B245's constant-preparation forecast assumes these are reused.
Comparison against the same-scope CKKS receiver and eligible latency
remain separate. The rounded case with prior gain error in B245
already shows why the prepared-input bound cannot be carried into
protected attention unchanged. The trust boundary includes exact
client release and CRT. The added Galois key publication changes the
joint key transcript. [Exact guard, keyless counterexample and protected-input witness](245-stories-parity-reply.md)

## Reproduction

Native source `2410ba7b6feac23c91983d3cbf1b4e16dcb409d2`.
The pinned generated receiver SHA-256 is
`6ef713dddffd90060165ae937e7c5d4bd4bd5bf0442dc49e7967da00a6bc2d72`,
and binary SHA-256 is
`74ad6eb629397c8db83458a9988ff47478cc6025e65c619a6db7d5b7695add58`.
The run used macOS 27.2.1 ARM64 on M1 Max, Go 1.25.2 and Lattigo
v6.2.0. It was an ordinary leased verification with GOMAXPROCS=2,
GOGC=100 and GOMEMLIMIT=2500MiB. The replay binds the source, actual
binary when supplied, passed run, overlay and the exact selected
fingerprints from B245. [Native log](../../benchmarks/batch-246-stories-parity-reply.log)

```sh
python3.12 -B -m experiments.stories_b245_parity_reply --verify
python3.12 -B -m experiments.replay_b246_stories_parity_reply --verify

lab="$PWD"
scratch="$(mktemp -d)"
source="$(git rev-parse HEAD)"
python3.12 -B -m experiments.b246_reply_overlay "$scratch/overlay"
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$scratch/input.json"
python3.12 -B tools/research_resources.py run --owner stories-parity-build --kind build \
  --cpu 2 --ram-mib 4096 --wait-seconds 90 -- env GOMAXPROCS=2 \
  go -C experiments/quantized test -p=2 -mod=readonly -overlay "$scratch/overlay/overlay.json" -c -o "$scratch/quantized.test"
(
  cd "$lab/experiments/quantized"
  python3.12 -B "$lab/tools/research_resources.py" run --owner stories-parity-native --kind verification \
    --cpu 2 --ram-mib 3500 --wait-seconds 90 -- env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2500MiB \
    MOLLU_B246_SOURCE="$source" MOLLU_B246_FIXTURE="$scratch/input.json" \
    MOLLU_B246_OVERLAY_SOURCE="$scratch/overlay/receiver.go" MOLLU_B246_RECEIPT="$scratch/native.json" \
    "$scratch/quantized.test" -test.run '^TestBatch246StoriesParityReply$' -test.count=1 -test.v
)
```
