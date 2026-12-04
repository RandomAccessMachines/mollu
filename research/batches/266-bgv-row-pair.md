# Batch 266 · Paired BGV rows meet exact capacity and miss the priced comparison

Close the priced ordinary BGV row-pair profile. Packing both root rows at N4,096 and N8,192 recovers the complete prepared residual and independent squared energy in exact arithmetic. At N4,096 one field ties the B263 native recurrent coefficient payload, and even the best modeled tight recurrent packet is larger. Two fields double the native recurrent coefficient payload. The selected least-price geometries also fail a clean canonical late-drop test in every energy slot. No encrypted execution or timing was performed. [Frozen protocol](266-bgv-row-pair-spec.md) · [Exact receipt](../../benchmarks/batch-266-bgv-row-pair.json) · [Compact CKKS incumbent](263-sharded-ckks-rms.md)

## Exact factors and field width

The sweep checked 3,808 combinations of gain and difference precisions, mean placements and clipping policies against both complex magnitude gates and the original energy chart. Both unclipped mean placements have 48 passing combinations and need at least 22 fraction bits. All 2,856 clipped cases fail. The least-width profile uses F10 gain, F12 difference and an offset rounded once and added after the head fold. Its model residual and normalized energy errors are `4.763996e-4` and `3.248253e-4`. The owner still supplies three kinds of encrypted operands. The residual and the energy are computed in the reference from those same operands. The corresponding B250 replicated-offset profile has the same 22-bit minimum.

The selected energy sum of squares spans `[61710560299379,204078968403026]` in F44 units. The centered width required by the original chart is `193238228200731`. Granting a single public lower anchor for this finite fixture reduces the width to `142368408103648`. The greatest common divisor of its energy differences is one, so exact common integer division saves no additional bits. For any alternative saturation at the same F44 energy unit, two outputs within `5e-4` of the model extrema still differ by at least the model span minus `1e-3`. With a single public offset, a field with `t` contiguous integer codes can represent a chart span of at most `(t−1)/(7·2^44)`. The exact inequality therefore requires `t ≥ 142273745687270`. This bound covers same-unit interval decoding and allows separate evidence for a different arithmetic representation or a variable scale.

## Wire and phase screen

| Comparison | Native recurrent coefficient bytes | Tight recurrent coefficient bytes | Tight first-use coefficient bytes |
| --- | ---: | ---: | ---: |
| N4,096 B263 CKKS small-P singleton | 1,376,256 | 1,162,240 | 1,651,712 |
| N4,096 BGV recentered one field | 1,376,256 | 1,165,312 | 1,552,384 |
| N4,096 BGV recentered two fields | 2,752,512 | 1,318,912 | 1,560,576 |
| N8,192 B264 CKKS paired-shard geometry | 1,703,936 | 1,439,744 | 2,871,296 |
| N8,192 BGV recentered one field | 1,703,936 | 1,437,696 | 2,478,080 |
| N8,192 BGV recentered two fields | 3,407,872 | 1,622,016 | 2,275,328 |

B263 native coefficient bytes derive from actual frames. The B264 row uses the frozen five-request, two-reply geometry and its minimal paired-shard key set, keeping the shared-union price separate. Tight numbers are modeled for both schemes. The BGV values grant the smallest compatible P and, for two fields, one bank for compatible realized material. This grants a modeled cold tight saving and a 2,048-byte tight recurrent margin at N8,192 against its matched geometry. Both margins depend on the priced arithmetic passing. The stronger N4,096 incumbent has lower modeled tight recurrent coefficient wire than all listed BGV shapes. The B264 reviewer independently derived the N8,192 recurrent counts and confirmed that the stock coefficient tie excludes codec headers. [B263 measured receipts](../../benchmarks/batch-263-paired-head-raw.json)

The N4,096 recentered one-field prime is `142368408256513`, with `Q=(281474976636929,2305843009213489153)` and `P=40961`. Each is an exact distinct prime congruent to one modulo 8,192. The B250 variance-only sufficient test for the first ordinary tensor requires about `108.176` log₂ units of Q at that field, above B263's `108`-bit no-P profile. The priced BGV QP exposure is about `124.322` log₂ units. Two-field profiles satisfy a smaller modeled threshold and retain their additional frames. Neither parameter check establishes security or a practical precision bound. The dependent square, the key-switch errors and the evaluations after the drop require further analysis. [Stock BGV parameters](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go) · [Dependent BGV error analysis](https://arxiv.org/abs/2611.30499)

The exact ring oracle covers both batching rows, cyclic feature wraps, and signed or public-interval CRT recovery of all 2,048 residual words and all 32 independent energy words. The clean late-drop diagnostic grants a centered representative of the recovered residual, zero masks, and public chart placement at readout. It squares at Q1, performs the stock component quotient in integer arithmetic, and folds at Q0. Every selected priced endpoint corrupts every physical energy slot. At N4,096 for the recentered field, 61 coefficients wrap after the fold. The first normalized field sum is `6249795675249` against `5388190218395`. This falsifies that clean representative at the priced endpoint. A larger Q0, different high-fold placement, or another error management mechanism needs its own paid comparison. The positive cold model does not justify a native run at these primes. [BGV modulus switching](https://eprint.iacr.org/2011/277) · [Alternative finite-field tensor and modulus management](https://eprint.iacr.org/2021/204)

## Reproduction and decision

The protocol was frozen at `11ab50fda0ca52feff178088a0f73dae7ede7ddc`. The exact screen ran with macOS arm64 and Python 3.12.12 under one cooperative CPU slot, lease `bf037c48-8d61-4050-aa04-3029e1ec32ff`. An additional check compared 3,285 signed rounding examples to Python rationals and reproduced the archived B250 canonical width and four error maxima. The receipt records the source, B170/B263 and quantizer-catalog digests and all chosen integer bases. This is a negative result for the priced fixed-point and stock provisioning family. Reopen modular evaluation with a proposed energy representation that retains independent encrypted recovery, predicts less paid wire than the compact CKKS control, and first survives an exact phase test at the proposed bases.

```sh
python3.12 -B -m experiments.stories_b266_bgv_row_pair --verify
```
