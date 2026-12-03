# Batch 240 · Early BGV drop qualifies the two-reply trained classifier

The selected three-prime BGV profile passed exact hidden, ordinary and packed release on all four held-out cohorts across two fresh keys. Its complete tight transaction was **6,809,664 B**, saving **434,176 B (5.99%)** against B236's admitted standard CKKS control. Each request retained all 64 encrypted input columns. Two packed ciphertexts carry all ten original score columns, with an empty evaluation-key bank. [Frozen protocol](240-bgv-early-drop-spec.md) · [Confirmation receipt](../../benchmarks/batch-240-bgv-early-drop-holdout.json)

| Exploratory row | Hidden and ordinary pass | Width-eight packed pass | Selected packing wraps, extrema / pilot | Complete tight wire |
|---|---:|---:|---:|---:|
| B049 incumbent | 2/2 | 0/2 | 16 / 9 | 7,218,240 B |
| A, early drop and no final drop | 0/2 | 0/2 | 2,503 / 2,503 | 6,991,936 B |
| B, early and final drops | 2/2 | 2/2 | 0 / 0 | **6,809,664 B** |
| C, early and final drops | 2/2 | 2/2 | 0 / 0 | 7,001,152 B |

Each row used one fresh key on extrema and pilot. Both B and C met the exact score gate, so the frozen byte rule selected B before access to the confirmation data. A preserved the exact hidden state but already lost all 5,120 ordinary scores per cohort at the second layer. It had 35,436 and 35,472 nonzero off-coset field residues in the unpacked final phases. The incumbent preserved ordinary output and failed solely after the new centered wraps during reply packing. Its first extrema witness sums to −5,151,161,880,169,044, then becomes 3,856,037,374,260,653 modulo the final prime. The resulting field change is 50,164 with zero contribution from off-coset residues. [Exploratory receipt](../../benchmarks/batch-240-bgv-early-drop-explore.json)

## Phase and wire accounting

For each actual ordinary drop, let `d` be the dropped prime, `Q` the retained product and `ρ_i` the centered remainder of ciphertext component i at d. The oracle checks each component's quotient on every retained limb. It reconstructs the centered T-scaled input phase `z` and the signed integer remainder phase `Φ_s(ρ)` by CRT. The resulting phase is `(z−T·Φ_s(ρ))/d mod Q`. All divisions were integral and the actual residues and scale metadata matched. The conditional remainder bound uses the ternary secret coefficient envelope on each actual degree. Existing Lean results give the finite-component phase identity and the centered decoding condition. The Go checks exercise the representation and pipeline on the recorded native inputs. [Phase lemma](../../Mollu/KeylessColumns.lean) · [Centered BGV decode theorem](../../Mollu/BGVDecode.lean) · [BGV modulus switching](https://eprint.iacr.org/2011/277)

B uses the realized ordered primes 1,125,899,906,826,241, 33,538,049 and 33,292,289. The first drop acts on degree two and the second on degree four. On the four held-out cohorts the largest absolute final centered T-scaled phase coefficient was 8,978,877,620,586. Even eight such terms sum to at most 71,831,020,964,688, below the final centered radius of 562,949,953,413,120. This bound covers the ambient packed phase for those realized ciphertexts. All 20,480 held-out scores per release arm were exactly correct. The holdout checked 1,802,240 component quotients, 327,680 phase coordinates across the two stage boundaries and 32,768 full packed phase coordinates. [Deterministic replay](../../benchmarks/batch-240-bgv-early-drop-replay.json)

| Qualified packet | Request | Reply | Total |
|---|---:|---:|---:|
| B236 standard CKKS | 6,946,848 B | 296,992 B | 7,243,840 B |
| B240 early-drop BGV | 6,553,632 B | 256,032 B | 6,809,664 B |

The BGV request uses three limbs with actual widths 50, 25 and 25, while the incumbent request used two 53-bit limbs. B uses one 50-bit limb at the reply. Codec, plaintext field, weights, exact score release and keyless degree-four computation stay within the original workload. The observed improvement belongs to the chosen prime chain and drop schedule together. Isolating the effect of drop order would require a same-chain paired control. Uniform precision, comparative security and complete CPU timing remain open.

## Verification and reproduction

The first public-only preflight caught a validator error. Lattigo generates primes using the requested root order 16,384 and instantiates the standard evaluation ring at order 8,192. The correction checked both facts independently and changed no prime, schedule or gate. That preflight used zero cryptographic draws. The corrected build used source `9aa3b3fe94acc92e37de0ca3f0702d46029bfc2b`, Go 1.25.2, Lattigo 6.2.0 and macOS ARM64. The public geometry test, native exploration, fresh holdout and executable-bound receipt replay passed. [Preflight log](../../benchmarks/batch-240-bgv-early-drop-preflight.log) · [Exploration log](../../benchmarks/batch-240-bgv-early-drop-explore.log) · [Holdout log](../../benchmarks/batch-240-bgv-early-drop-holdout.log)

The next complete comparison can include this exact BGV configuration alongside the strongest qualifying CKKS transactions under the same output gates. Charge its two drops, three-limb request, reply combining and client release. The packet result alone supplies no latency ranking.

```sh
export MOLLU_B240_ROOT="$PWD"
export MOLLU_B240_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B240_OUTPUT="$(mktemp -d)"
python3.12 -B tools/research_resources.py run \
  --owner mollu-b240-explore --kind experiment --cpu 1 --ram-mib 4096 \
  --scratch-mib 96 --wait-seconds 45 -- env GOMAXPROCS=1 GOGC=100 sh -eu -c '
    cd "$MOLLU_B240_ROOT/experiments/quantized"
    go test -mod=readonly -p=1 -c -o "$MOLLU_B240_OUTPUT/quantized.test"
    "$MOLLU_B240_OUTPUT/quantized.test" -test.run "^TestBatch240PublicPrimeGeometry$" -test.count=1
    MOLLU_B240_MODE=explore MOLLU_B240_RECEIPT="$MOLLU_B240_OUTPUT/explore.json" \
      "$MOLLU_B240_OUTPUT/quantized.test" -test.run "^TestBatch240EarlyBGVDrop$" -test.count=1 -test.v
  '
if python3.12 -B -c 'import json,sys; sys.exit(not json.load(open(sys.argv[1]))["selected_profile"])' \
  "$MOLLU_B240_OUTPUT/explore.json"
then
  python3.12 -B tools/research_resources.py run \
    --owner mollu-b240-holdout --kind verification --cpu 1 --ram-mib 4096 \
    --scratch-mib 32 --wait-seconds 45 -- env GOMAXPROCS=1 GOGC=100 sh -eu -c '
      cd "$MOLLU_B240_ROOT/experiments/quantized"
      MOLLU_B240_MODE=holdout MOLLU_B240_EXPLORE="$MOLLU_B240_OUTPUT/explore.json" \
        MOLLU_B240_RECEIPT="$MOLLU_B240_OUTPUT/holdout.json" \
        "$MOLLU_B240_OUTPUT/quantized.test" -test.run "^TestBatch240EarlyBGVDrop$" -test.count=1 -test.v
    '
fi
python3.12 -B -m experiments.replay_b240_bgv_early_drop \
  --explore "$MOLLU_B240_OUTPUT/explore.json" --holdout "$MOLLU_B240_OUTPUT/holdout.json" \
  --binary "$MOLLU_B240_OUTPUT/quantized.test" --require-admission
```
