# Batch 305 · Public recentering qualifies a stronger dense CI comparison

Using public score centers derived from two calibration panels admits multiplier **166** on the existing CI basis. The same headroom rule with the original centers admits **96**. Recentered CI passed all four independent encrypted draws on the two frozen fixtures. Original CI failed one of four. Both use **8,431,680 bytes**, the same two ciphertext level drops and tensor schedule, and an empty evaluation-key bank. This supplies a stronger CKKS control for the fixed dense classifier task. The follow-up ideal homogeneous-packet counterexample limits its scope. [Frozen contract](305-ci-recenter-spec.md) · [Exact public screen](../../benchmarks/batch-305-ci-recenter-exact.json) · [Native receipt](../../benchmarks/batch-305-ci-recenter-raw.json)

The server publishes the score-bias representation `bⱼ−cⱼ`; the existing client release adds `cⱼ` and recovers the original score. Choosing the midpoint of the two public panel means minimizes the largest of their absolute centered DC coefficients over integer centers, with the frozen tie rule. For any nonconstant ideal coefficient the full CI embedding has zero-mean cosines of mean square one half. Applying Cauchy–Schwarz to the centered scores gives the exact squared bound `Var(y)/2`. This term is invariant under the choice of center. All 12 ideal profile/scale decisions were conclusive under the `3Q0/8` guard. A separate native scan inverse-transformed and CRT-reconstructed 40,960 words per panel for all 12 profiles and recovered the same decisions using the actual full Q basis. This binds the screening to the binary64 encoder and its actual integer output. The exact calculation does not bound fresh encryption error.

| Public centers | Selected input multiplier | Peak native calibration coefficient over both panels | Draw qualification |
|---|---:|---:|---:|
| Original B046 | 96 | 65,752,852,833,682,648 | 3/4 |
| Mean-midpoint `[518,312,259,203,1209,201,322,410,352,589]` | 166 | 20,425,408,423,711,156 | 4/4 |

Native qualification selected the scales before opening either encrypted fixture. The two panels comprise repeated B046 training-calibration rows and separate synthetic symbols. The two encrypted fixtures comprise B301's 1,536 archived and 2,560 synthetic rows, and a fresh 4,096-row synthetic domain. Each entry below is the maximum complex error over all original scores in one draw. Every hidden gate passed. Original m96 missed one release gate at synthetic slot 1522, column 9, by returning `2207.3993766839285` against `2207`. The rounded integer remained correct. The recentered draws also returned every rounded score exactly. The original failed gate remains part of the raw receipt and the replay result.

| Profile | B301 draw 0 | B301 draw 1 | Fresh draw 0 | Fresh draw 1 |
|---|---:|---:|---:|---:|
| Original m96 | .1155354 | .1661222 | .1650699 | **.3993767, fail** |
| Recentered m166 | .0761903 | .0922203 | .0719288 | .0582941 |

The changed public biases and unchanged client add cost no additional ciphertext operations, modulus limbs, or keys. The compact descriptor binds the centers and multiplier; the existing request and reply packets remain 6,946,848 and 1,484,832 bytes. The observed coefficient peaks at the selected profiles are 65,632,623,635,575,289 and 22,163,397,163,590,553, taken over each profile's four centered final reply observations. They describe the actual retained residues. Both interventions change together in the encrypted comparison, and the samples use separately generated masks and secrets. The stage checks locate the old gate miss at release without identifying an isolated contribution from centering versus scale or a general noise law. The greatest benefit established here is the wider admissible scale and sampled accuracy, with no latency or matched-security ranking.

## Boundary witness and decision

Advance `m=166` with the recentered plan as the fixed-workload CI comparison. Keep arbitrary-packet admission open. An independently suggested exact scope check repeats fresh synthetic row 2 in every slot, a legal slot vector for this model. Its clear score for column 4 is `7175`, so the recentered constant is `5966`. Under the selected final scale its ideal DC coefficient is about `0.52267113·Q0`, above the centered radius. The new replay computes the exact fraction. This demonstrates an out-of-range ideal packet without changing or extending the frozen encrypted campaign. A general service would need a valid packet-domain condition or a stronger representation. A trade-off between calibration margin and noise remains for such a condition.

The integration Lean example uses the existing centered coefficient
capacity theorem and the explicit ideal CI mean premise. If every
decoded real slot were within `1/4` of `5966`, its mean would be at
least `5966 − 1/4`. The exact centered Q0 mean bound lies below that
threshold. This rules out satisfying the all-slot contract by any
centered ideal phase for the repeated row. The binary64 FFT and Go
runtime remain separate correspondence obligations.
[Lean example](../../experiments/ReferenceCIDenseHeadroom.lean) ·
[Independent review](../reviews/batch-305-independent.md)

## Reproduction

The native correctness run used clean source `18a38c362fa435f92f47812376e59edf48e9980b`, Go 1.25.2 and Lattigo v6.2.0 on macOS arm64, with one ordinary CPU verification lease `cd78107a-3ba8-4bb0-a973-584bca39d9f8`. It generated eight fresh secret and ciphertext draws. The exact and archive replays ran with Python 3.12.12. The archive reproduces acceptance from the JSON draw results. The native test process also exits successfully after a complete run that records a finite rejection. Timing and matched security remain open. [Native log](../../benchmarks/batch-305-ci-recenter.log) · [Archived replay](../../benchmarks/batch-305-ci-recenter-replay.json)

```sh
python3.12 -B -S -m experiments.replay_b305_ci_recenter --verify
python3.12 -B -m experiments.stories_b305_ci_recenter --archive "$MOLLU_B305_ARCHIVE" --verify
lake env lean experiments/ReferenceCIDenseHeadroom.lean
```

To repeat the encrypted qualification, use the frozen native revision, an absolute path to the pinned Optdigits archive, and a fresh output directory. From that checkout run:

```sh
export MOLLU_B305_SOURCE="$(git rev-parse HEAD)"
export MOLLU_B305_OUT="$PWD/.check/b305-repro"
mkdir -p "$MOLLU_B305_OUT"
python3.12 -B tools/research_resources.py run --owner mollu-b305-ci-recenter --kind verification \
  --cpu 1 --ram-mib 2200 --scratch-mib 120 --wait-seconds 25 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2200MiB sh -eu -c '
    go -C experiments/quantized test -mod=readonly -p=1 -c -o "$MOLLU_B305_OUT/quantized.test" .
    cd experiments/quantized
    MOLLU_B305_RECEIPT="$MOLLU_B305_OUT/native.json" \
      "$MOLLU_B305_OUT/quantized.test" -test.run "^TestBatch305CIRecenter$" -test.count=1 -test.v
  '
```
