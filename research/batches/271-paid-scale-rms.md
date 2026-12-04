# Batch 271 · One paid prime restores the coefficient ingress

Keep the paid coefficient ingress for the next correctness gate. Both B265 layouts preserved the original residual accuracy through two fresh paired key blocks. They also produced the correct 32 energy coefficients and passed the actual ratio-eight ScaleDown entry. B270's ingress failed before the diagonal map because lowering the prepared factor scales lost accuracy. Paying one extra producer prime lets the energy copy reduce its scale after the original residual is available. [Frozen protocol](271-paid-scale-rms-spec.md) · [B270 failed first gate](270-low-diagonal-rms.md) · [Native phase and object receipts](../../benchmarks/batch-271-paid-scale-rms-raw.json)

## Executed phase path

The producer appends exact prime `q2=1099511922689` to B265's Q chain. This is a 41-bit integer, congruent to one modulo 16,384 and prime by exact trial division. Prepared factors retain their B265 encoding scales. The Q1 residual reply drops the additional limb without rescale. It preserves all 32,768 retained NTT words after completing the native residual path at Q2. On the independently retained energy branch the server multiplies each Q2 limb by `k=1073742112` and increases the scale metadata by that integer. Every multiplication was checked on all 49,152 active NTT words, using the exact two-word residue. Native rescale drops `q2`. The resulting effective input scale for both squares is `2^51·k/q2=2^41·(1−1/q2)`. C keeps its internal packed residual at `2^50` before this reduction and uses the original two numerator retags to attain the same effective scale. The square, early center, Q1 diagonal map, `q1` rescale and Q0 feature fold then produce 32 coefficient values at exact scale `7·(2^51·k/q2)^2·2^19/q1`, up to the backend's scale representation. The residual and coefficient expectations both follow the same initial ciphertext lineage. [Compiled source](../../experiments/quantized/stories_b271_paid_scale_test.go)

| Layout | Max model residual | Max model coefficient energy | Max off-support coefficient error | Largest strict principal phase |
| --- | ---: | ---: | ---: | ---: |
| B, paired shards | `3.105727e-4` | `1.880531e-4` | `1.731436e-10` | `0.0857923697` |
| C, shared-head two-cut | `3.190671e-4` | `1.959872e-4` | `2.301771e-9` | `0.0857924467` |

The strict clone uses `2^51` metadata and `logSlots=4` without changing the coefficient arrays. Every actual Q0 NTT word then matches multiplication by two, the output scale is `2^52`, and every decrypted centered coefficient matches its exact modular counterpart. Each measured phase stays strictly inside `1/8`. The remaining real coefficient support is small in these draws. This intake result leaves ModUp, the necessary raised trace, the compatible CtS coordinate reference and the periodic inverse-RMS polynomial open. [Exact replay](../../benchmarks/batch-271-paid-scale-rms-replay.json) · [B269 centered lift witness](269-periodic-rms.md#why-the-high-trace-remains)

## Cost and scope

Five Q2 requests cost 1,967,830 B. The Q1 residual and Q0 coefficient reply add 262,478 B and 131,390 B. The resulting 2,361,698 B packet is 655,440 B larger than B265's prepared packet at its own different energy layout. The shared ordered union contains four Q2 objects, ten Q1 objects, and five Q0 objects. It costs 7,736,576 B seeded native and 15,466,496 B expanded coefficients per draw. Rotation by 16 serves a Q1 diagonal consumer and a Q0 feature consumer from one Q1 key in the shared union. The active subsets of the actual shared objects sum to 6,818,704 B for B and 6,294,032 B for C. The respective public diagonal coefficients occupy 6,291,456 B and 3,145,728 B. These are allocations of represented coefficient arrays and actual object lengths, with no process-residency endpoint. Both energy representations and consumer costs matter before ranking deployment alternatives.

The added prime raises the maximum exposed QP size from approximately 161 to 201 bits. Both arms retain the same ordinary sampler law and actual union within a block. This gives no security equivalence to the two-level producer, joint related-key reduction, or uniform precision certificate. The scout issues no bootstrap keys and includes no ModUp or timing. Its useful result is that the B269 coefficient plan has native precision and a valid intake when scale reduction is paid explicitly. The complete cost may still erase its advantage over the stock continuation. The next gate is a bounded ModUp and sparse CtS phase check from these exact producer outputs, before accepting a periodic functional evaluation or amortized performance claim.

## Reproduction

Compiled source `6b0e36006b3001bfe82ba3fe8fb30bd930263981`; Darwin ARM64, Go 1.25.2, Lattigo v6.2.0. The native execution used one cooperative CPU under reservation `eb9d5888-f509-4d47-8e99-e0bc78ad1ecb`. The exact Python 3.12.12 verifier derives the bank union from the two independent operation demands, recovers every chart coefficient and off-support norm, checks the discrete principal peak, and reconstructs all four complex residuals from native words. [Native log](../../benchmarks/batch-271-paid-scale-rms.log)

```sh
python3.12 -B -m experiments.replay_b271_paid_scale \
  | diff - benchmarks/batch-271-paid-scale-rms-replay.json

# Use a clean checkout of the compiled source and a fresh receipt path.
out=$(mktemp -d "$PWD/.check/b271.XXXXXXXX")
python3.12 -B -m experiments.stories_b219_small_field_receiver --fixture > "$out/fixture.json"
source_rev=$(git rev-parse HEAD)
python3.12 -B tools/research_resources.py run --owner mollu-b271-paid-scale --kind verification \
  --cpu 1 --ram-mib 2600 --scratch-mib 160 --wait-seconds 30 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B271_SOURCE="$source_rev" \
  MOLLU_B271_RECEIPT="$out/native.json" MOLLU_B271_FIXTURE="$out/fixture.json" \
  go -C experiments/quantized test -mod=readonly -p=1 -count=1 -v -run '^TestBatch271PaidScaleRMS$'
```
