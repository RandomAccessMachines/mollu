# Batch 262 · Native rounding breaks the affine mask rectangle

The priced split BGV path failed the folded residual gate on both independent draws. The three prepared inputs, first tensor, first relinearized product and merged state matched every field slot. At the first audited state after the three head folds, all 16,384 slots differed in each field and variant. The eight signed releases each missed all 2,048 residual values and all 32 energies. The four clear perturbed variants meet the original prepared and model gates. Close promotion of this profile. The run did not inspect precision between the individual head folds. [Frozen protocol](262-native-rounded-mask-spec.md) · [Native receipt](../../benchmarks/batch-262-native-rounded-mask-raw.json) · [Exact replay](../../benchmarks/batch-262-native-rounded-mask.json)

The native mask check can be interpreted separately from the failed release. Within each field one encrypted ingress produces all four variants, the head mask agrees at each step, and every high square has the same degree-two component and relinearization correction. The checked mask differences agree with `2t a δb`. After scaling by 64, the mixed mask is zero at all 16,384 coordinates in both high limbs. After stock centered division it is nonzero in 21,854 of 65,536 coordinates. Each of the 524,288 checked component quotients agrees with independent centered remainder arithmetic.

| Draw | Field | Carry −1 | Carry 0 | Carry +1 |
| --- | ---: | ---: | ---: | ---: |
| 0 | 14,123,009 | 2,773 | 11,027 | 2,584 |
| 0 | 14,155,777 | 2,683 | 10,999 | 2,702 |
| 1 | 14,123,009 | 2,850 | 10,832 | 2,702 |
| 1 | 14,155,777 | 2,757 | 10,824 | 2,803 |

The mixed quotient obeys `d c = ρ10+ρ01−ρ11−ρ00`. The centered remainder bounds force `c` into `{−1,0,+1}`. The first negative witness in draw 0 at `t=14123009` is coordinate 3. Its four last-limb residues are `(80127880723,378253035727,350846800490,99216469285)`. The resulting signed carry is −1. Lean proves the modular statement from the four centered decompositions and the affine high congruence. One realized nonzero mixed difference falsifies the corresponding affine inheritance. A single rectangle supplies neither a rank estimate nor a noise law. [Lean statement](262-rounded-rectangle-proof-spec.md) · [Independent review](../reviews/batch-262-independent.md)

The P17 issuer uses four Q1 keys, with 3,146,416 serialized seeded bytes and 6,292,336 expanded object bytes, shared across both fields with the same realized secret. The worker decodes the two outputs only after evaluation. It uses phase coefficient projection of the complete rounded ciphertext to check the module readout. These are correctness diagnostics and object sizes, with no timing or security ranking. Compact B254 CKKS remains the native incumbent for the prepared residual and energy contract. [Module control](260-coefficient-projection.md) · [Native CKKS](254-native-four-key-fold.md)

## Reproduction

Go 1.25.2 with Lattigo v6.2.0 ran on macOS ARM64 under correctness lease `f25d0cda-5cf5-4304-b2a1-bfc7a86551a2`, compiled at `d433f7d27b45aea8bcd70da791cb2c7b46598290`. The fixture SHA-256 is `075e6612a9dac0649a28e5b585b79afade7d08e2badba5e92eb81e3ba7ce58ac`. The receipt SHA-256 is `981fc0b6f90eab4a2bf18b93dea5992f272159b7fb2f17299f858b06d2f1822d`. The compiled binary SHA-256 is `1972f986fc47729e62813a33777f359b6699df53fd290263197ab7bfca536d65`. The numerical result concerns these fresh draws and this fixed profile. [Prior modulus-switching construction](https://eprint.iacr.org/2011/277)

```sh
python3.12 -B -m experiments.stories_b262_rounded_masks --verify
mkdir -p .check
export MOLLU_B262_OUT="$(mktemp -d "$PWD/.check/b262-repeat.XXXXXXXX")"
export MOLLU_B262_FIXTURE="$MOLLU_B262_OUT/fixture.json"
export MOLLU_B262_RECEIPT="$MOLLU_B262_OUT/native.json"
export MOLLU_B262_SOURCE="$(git rev-parse HEAD)"
python3.12 -B -m experiments.stories_b262_rounded_masks --fixture > "$MOLLU_B262_FIXTURE"
python3.12 -B tools/research_resources.py run --owner b262-native --kind verification \
  --cpu 1 --ram-mib 3072 --scratch-mib 300 --wait-seconds 80 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB sh -eu -c '
    go -C experiments/quantized test -mod=readonly -p=1 -c -o "$MOLLU_B262_OUT/quantized.test"
    "$MOLLU_B262_OUT/quantized.test" -test.run "^TestBatch262NativeRoundedMask$" -test.count=1 -test.v
  '
python3.12 -B -m experiments.stories_b262_rounded_masks \
  --raw "$MOLLU_B262_RECEIPT" --binary "$MOLLU_B262_OUT/quantized.test"
```
