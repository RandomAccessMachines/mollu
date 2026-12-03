# Batch 244 · Smaller standard CKKS chains missed the packed score gate

The three frozen chains reached the 6,809,664 B early-BGV wire budget. All six exploratory evaluations failed the unchanged 0.25 packed complex gate. The original standard CKKS chain passed both cohorts at 7,243,840 B. The selection rule admitted no chain to the fresh-key holdout. These are classifier accuracy and wire results from one key per profile. [Frozen protocol](244-std-lean-chain-spec.md) · [Exploratory receipt](../../benchmarks/batch-244-std-lean-chain-explore.json) · [Native log](../../benchmarks/batch-244-std-lean-chain-explore.log)

| Keyless profile | Request (B) | Packed reply (B) | Total (B) | Maximum paired error, extrema / pilot | Incorrect rounded packed scores, extrema / pilot |
|---|---:|---:|---:|---:|---:|
| B241 standard CKKS | 6,946,848 | 296,992 | 7,243,840 | 0.055315 / 0.012653 | 0 / 0 |
| CKKS A | 6,488,096 | 261,152 | 6,749,248 | 0.626893 / 0.325371 | 4 / 0 |
| CKKS B | 6,488,096 | 256,032 | 6,744,128 | 0.418095 / 0.341574 | 0 / 0 |
| CKKS C | 6,553,632 | 256,032 | 6,809,664 | 0.582214 / 0.445664 | 4 / 0 |

The encoded requests and two-object replies round-tripped exactly as stored. The native oracle checked `(phase − remainder phase)/q_d` modulo the retained basis at both ordinary rescale steps, with the same realized ciphertexts before and after each step. It then checked each packed phase against the signed sum of the original degree-four phases. Across the eight evaluations, all 3,604,480 component quotients, 655,360 phase quotients and 65,536 ambient packed phase coordinates matched. These observations had zero centered wraps at the two audited drops and at packing. Public coefficient range checks and native hidden gates passed in all eight evaluations. Peak post-drop hidden score errors increased from `7.015e-5` in the control to `4.115e-4`, `5.249e-4` and `5.335e-4` in A, B and C. The profile changes affect several noise and rounding contributions, and the test measures their combined effect. [Archived replay](../../benchmarks/batch-244-std-lean-chain-replay.json) · [Centered CKKS rescaling](https://eprint.iacr.org/2016/421)

## Fixed-scale range obstruction

With the original dropped primes and input scale `S`, the final scale is `F = (S²/q₂)²/q₁`. The wire formula `64 + 65536·(b₀ + b₁ + b₂) + 5120·b₀` permits at most 51 bits in the surviving prime at the B240 budget, where `b_i` is the fixed-width limb encoding size. A centered coefficient can therefore decode to magnitude at most `(2^50 − 1)/F ≈ 713.403`. In the small standard ring, the 512 roots used in the release are powers with exponents `1 mod 4`. Averaging the decoded slots leaves the constant and the `X^512` coefficient, which takes the imaginary direction. The public pilot's column 7 mean after the original score centering is exactly `5931319/256 = 23169.21484375`. Meeting the packed gate would put the imaginary decoded mean within 0.25 of this value. The fixed-scale, fixed-drop-prime family is thus excluded at the target wire budget.

The post-experiment public check also rules out rescuing that family with an additional constant per column. Nearest-integer public pilot means leave the largest absolute DC component at 0.4375 on the pilot and 6224.10546875 on extrema. The direct double-precision transform puts the largest absolute non-DC component between 205 and 206 on the pilot and between 8588 and 8589 on extrema. For extrema, a separate exact check uses grouped score sums and rational sine and cosine enclosures at `π/8`. It encloses the imaginary part of the normalized transform at index 384 of columns 8 and 9 in `[−2199046979/256000, −4393075819/512000]`. Any constant offset leaves this coefficient unchanged. A 0.25 complex slot error changes the corresponding normalized transform coordinate by at most 0.25, so the old scale requires `q₀ ≥ 27,082,023,306,011,030` even with arbitrary constant offsets. That requires at least 55 bits. This argument uses exact canonical decoding and the fixed output geometry. Different scales, stage schedules or release representations need their own checks. [Replay code](../../experiments/replay_b244_std_lean_chain.py)

## Verification and decision

Local macOS ARM64 with Go 1.25.2 and pinned Lattigo 6.2.0 compiled source `182656d56e8dba2e84129b63ce5d84a7181a047c` and executed the one-CPU native exploration. The executable SHA-256 is `df710057a2fa9fa4cc8bd670b4cf90eade2e1deb05f015b8ffa8ef68460e640f`. Exact archive replay with CPython 3.12 also checked the recorded executable. The experiment supplies no new timing, uniform precision certificate or comparative security conclusion. The standard CKKS comparator and the B240 early BGV comparison retain their established scope. A further CKKS experiment needs a public release representation or scale schedule with an explicit coefficient bound and a stronger reason to retain sufficient precision through both drops. Repeating the three profiles or applying constant offsets at the old scale leaves the demonstrated failure in place. [B241 comparison](241-early-bgv-transaction.md) · [B240 admitted early BGV profile](240-bgv-early-drop.md)

```sh
python3.12 -B -m experiments.replay_b244_std_lean_chain --verify

export MOLLU_B244_ROOT="$PWD"
export MOLLU_B244_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B244_OUTPUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run \
  --owner mollu-b244-lean-ckks --kind verification --cpu 1 --ram-mib 3072 \
  --scratch-mib 96 --wait-seconds 45 -- env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    cd "$MOLLU_B244_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B244_OUTPUT/quantized.test"
    MOLLU_B244_MODE=explore MOLLU_B244_RECEIPT="$MOLLU_B244_OUTPUT/explore.json" \
      "$MOLLU_B244_OUTPUT/quantized.test" -test.count=1 -test.v -test.run "^TestBatch244StdLeanChain$"
  '
python3.12 -B -m experiments.replay_b244_std_lean_chain \
  --explore "$MOLLU_B244_OUTPUT/explore.json" --holdout "$MOLLU_B244_OUTPUT/holdout.json" \
  --binary "$MOLLU_B244_OUTPUT/quantized.test"
```

If a fresh exploration selects a profile, the replay expects its holdout. Run the same compiled test with `MOLLU_B244_MODE=holdout`, `MOLLU_B244_EXPLORE` pointing at the fresh exploration and `MOLLU_B244_RECEIPT` set to the fresh holdout output, under the same one-CPU launch settings. Selection binds the holdout to that exploration and the executable.
