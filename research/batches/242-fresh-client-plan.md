# Batch 242 · Fresh clients reuse both prepared classifier plans

Packed standard CKKS and early BGV each passed both 512-query confirmation cohorts with independently issued client keys. Each arm used one prepared public plan. Its ciphertext-only server workspace was reused serially, while the clients owned separate native encoders, private plaintext buffers, encryptors and decryptors. The preflight establishes a comparable first-transaction boundary. It collected accuracy and transport evidence. [Frozen specification](242-fresh-client-plan-spec.md) · [Native receipt](../../benchmarks/batch-242-fresh-client-plan-raw.json)

| Profile | Fresh-client transactions | Correctly released scores | Largest score gate error | Complete wire |
|---|---:|---:|---:|---:|
| Packed standard CKKS | 2/2 | 10,240 | 0.0238204 complex-paired | 7,243,840 B |
| Early BGV | 2/2 | 10,240 | 0 exact integer | 6,809,664 B |

Public preparation creates the parameter rings, immutable codec descriptors, BGV projection roots and joint score basis, weights, biases, tensor constants, frame fingerprints and reply factors. Each client setup then creates a native key, encryptor, decryptor and two native encoders with private pools and plaintext buffers. Lattigo constructs encoder-internal tables at the same time as those pools. Charge that construction to fresh client setup in both profiles. The mutex covers the shared server's ciphertext evaluation and packing. The client factory and evaluator run in one trusted test process. Frame fingerprints identify compatible public layouts. Routing each encrypted reply to its intended client remains a separate protocol responsibility.

The two clients shared the prepared material and sent distinct encrypted requests. The worker evaluated requests 0 and 1 in sequence and the client contexts opened replies in reverse order. Both native hidden and released-score gates passed. Repeating each original request after both releases reproduced identical reply bytes and hidden ciphertext coefficients and metadata. Public weights, biases, scale settings, projection roots, frame headers and reply factors retained the same digest. A separate transparent differential compared the new client-bound codecs to the original B241 input and reply codecs. All four comparisons matched plaintext words and metadata and decoded values. These checks cover the stated serial worker ownership contract. [Go preflight](../../experiments/quantized/two_stage_b242_fresh_client_test.go) · [Replay](../../benchmarks/batch-242-fresh-client-plan-replay.json)

For first-transaction timing, start before fresh client construction and stop after the first complete release. Both sides should charge the private encoder constructors, key generation and all codec and evaluation work used by the transaction. Keep the extra frame restorations, trusted hidden and reference checks, repeat evaluations and fingerprints used by this preflight outside that span. The server delivers reply bytes to the client, with any hidden ciphertexts confined to the diagnostic path. Public preparation and the single ciphertext workspace already exist. B241's prepared-transaction result retains its original scope. [B241 comparison](241-early-bgv-transaction.md)

## Verification

The targeted native tests ran on macOS ARM64 with Go 1.25.2 and Lattigo 6.2.0 under one ordinary CPU lease. Compiled source `173040c1729de6691625e10e61575f635a9ece38` and the executable SHA-256 are recorded in the receipt. The deterministic replay matched the archived summary and the retained executable. The focused result establishes readiness for a separate first-transaction experiment. Fresh-session runtime, multi-worker behavior, uniform accuracy and comparative security remain open. [Native log](../../benchmarks/batch-242-fresh-client-plan.log)

```sh
export MOLLU_B242_ROOT="$PWD"
export MOLLU_B242_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B242_OUTPUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run \
  --owner mollu-b242-fresh-client --kind verification --cpu 1 --ram-mib 2048 \
  --scratch-mib 96 --wait-seconds 45 -- env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    cd "$MOLLU_B242_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B242_OUTPUT/quantized.test"
    MOLLU_B242_RECEIPT="$MOLLU_B242_OUTPUT/raw.json" "$MOLLU_B242_OUTPUT/quantized.test" \
      -test.count=1 -test.v -test.run "^TestBatch242(ClientCodecBinding|FreshClientPlan)$"
  '
python3.12 -B -m experiments.replay_b242_fresh_client \
  --raw "$MOLLU_B242_OUTPUT/raw.json" --binary "$MOLLU_B242_OUTPUT/quantized.test" --require-pass
```
