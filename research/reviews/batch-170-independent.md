# Independent review of Batch 170

The tuned CKKS control carries the actual encrypted projected attention through the current token's residual and first MLP RMSNorm on the pinned two-token workload. The initial native inverse failed at the first baby-step coefficient multiplication. The tuned profile passed on all three fresh-key draws and their warmups. The two profiles differ in the consumed energy-square prime. Both remain diagnostic.

## Prune boundary and packing

Prune's `packedBlock.layer` consumes `attention_mixed` in `residualMat`, applies the public output matrix, adds the skip, and calls `rmsAt`. The real evaluator traces `attention_output_projection`, `attention_residual`, `rms_mlp_variance`, `rms_mlp_inverse`, and `rms_mlp`. B154 issues the public output matrix inside the projected value contributions. Its output therefore starts at `attention_output_projection`. The stock Prune diagnostic owns a different parameter chain and expects contiguous real features with padding. The B170 comparison uses Mollu's native Lattigo evaluator, its existing paired-complex packing, the pinned model's actual skip and gamma, and a degree-15 fit to the same real inverse-root target. Prune's fitted degree-8 seed with two Newton steps remains a different executable circuit. [Prune packed model](https://github.com/RandomAccessMachines/prune-fhe/blob/92f74869e20f9c9b07b7cb6cd7938004769234ed/models/calibration/packed.go) · [Batch 170 specification](../batches/170-projected-residual-rms.md)

At occupied lane \(q\), head group \(h\), and complex feature pair \(f\), the physical offset is \(q+32h+256f\). The three head shifts by 32, 64, and 128 sum eight adjacent head contributions. Let \(S_f\) be their sum at head group zero and \(P_h(f)\) the prefix through head \(h-1\). Before adding the skip, group \(h\) therefore contains \(S_f-P_h(f)+P_h((f+1)\bmod32)\). This applies to both real features in a pair. Offsets \(256,512,1024,2048,4096\) stay inside the same \(q,h\) and independently sum the 32 paired Hermitian squares. The gamma mask is applied separately on each real and imaginary coordinate and zeros the unused groups in exact slot arithmetic. It has measured finite CKKS leakage.

The independent standard-library oracle reads the FP32 checkpoint and reconstructs the raw mixed attention with the original two-score normalization, RoPE, and the GQA KV map. Its separate \(W_O\) projection agrees with the 33 archive rows within \(2.00\times10^{-15}\). Its independently evaluated P47/F13 guard variances match the executable fixture within \(2.78\times10^{-17}\). The original head-zero variance range is \([0.0548302,0.1813041]\) on those 33 rows. The fitted guard variances range from \(0.0371124898\) to \(0.1819974176\). These are finite binary64 checks. Using only the projection gate \(5\times10^{-4}\), a direct perturbation bound on those same rows permits final component error up to \(3.735\times10^{-3}\) before the suffix rounding error. The measured final error has its own gate and evidence.

## Parameter and source binding

Both profiles recover exactly the B154 ordered Q chain by concatenating their Q0 with Q7 through Q14:

```text
87961108481 17173774337 17186357249 17186947073 17172791297 17172594689 17187667969 71468187649 17185570817
```

The exact join is `original_q[:1] + added_q + original_q[1:]`, with six added limbs. The original and tuned added limbs are respectively:

```text
17179672577 17180262401 17179410433 17180393473 17181442049 17183014913
17179672577 17180262401 17179410433 17180393473 17181442049 120259674113
```

Both use \(N=16{,}384\), 8,192 complex slots, and \(P=[4503599627763713]\). The tuned Q6 is the first prime of the stated search form at \(k=18\), verified by the deterministic seven-base 64-bit Miller–Rabin test over candidates \(k=0,\ldots,18\). Since \(64r=7\), the normalized variance entering the inverse has scale \(7\cdot 2^{68}/q_6\). This has log2 scale 36.80709078 in the first pilot. The pinned width-four baby-step simulation puts the leading accumulator at log2 34.31582 while its T3 input is at 42.42110, explaining the backend failure. The corrected prime gives log2 scale 33.99999292. The inverse still uses the same polynomial and the output still leaves at Q0 and \(2^{34}\).

The tuned pilot and three-draw profile matched all 105 source hashes, fixture digest, and executable digest. The original pilot's successor source digest differs from the final checkout. Reversing exactly the Q6 insertion in the final source and removing the added `successorSquareQ` constant reproduces the old file's recorded digest `661d4542e63d9fb87d6ff443e36e41194e60bcc89b726d57235a9339f7b95ad2`. The other recorded package sources are unchanged. Independent replay inspected archived native outputs and did not rerun the encrypted executable. The three artifact SHA-256 digests are `f5d6de58683274d67e86dc8216aaf0c4c49ad0a2e853a5ccf45a74f3907cef5c`, `e4aa30c0143cdef235e8c9d865262af265f32796239cbf24e92f5c02ef09069a`, and `17facfb7f1e80f737105b65be0f4ddc4e9df9fe21a665225429747c9a9094592` for original pilot, tuned pilot, and tuned profile respectively.

## Executed evidence and proof scope

| Tuned three-draw profile check | Worst error |
| --- | ---: |
| Projected maximum component | `2.97386e-4` |
| Residual complex magnitude | `3.23614e-6` |
| Normalized energy coordinate, complex | `6.32459e-6` |
| Inverse complex magnitude | `3.63819e-5` |
| Output versus fitted reference, complex | `8.64494e-6` |
| Output versus original model, maximum component | `6.93361e-4` |
| Unused output slot complex magnitude | `4.75941e-6` |

The six profile evaluations checked 1,024 complex output slots, 8,192 energy and inverse slots, and immutable input bytes. The actual normalized energy range maps to a real variance interval of approximately \([0.03711240,0.18199765]\), with normalized imaginary magnitude below \(5.983\times10^{-6}\). Output has degree one, the standard batched NTT convention, and remains at Q0 with scale \(2^{34}\). The profile fields are checked in the runtime admission path. The actual key bank serialized size is 308,829,518 B and its coefficient payload is 308,805,632 B. Total request size is 17,828,692 B, and reply size is 262,462 B. Whole-workload process CPU samples are 931.424, 915.752, and 847.965 ms, with a median 156.571 ms for the measured residual and RMS suffix. This is a single-arm diagnostic with allocation volume recorded separately. Full QP is about 569.2208 log2 bits. The security obligations and uniform error remain open.

`paired_feature_energy` proves the Hermitian energy identity and `paired_feature_weight` proves the gamma split on exact complex values. The cyclic rotation lemma establishes the group-preserving stride on its layout premises. The earlier cyclic-head identity has a different layout premise and the B170 unused head groups have the prefix-shift behavior above. The numerical and metadata admissions exercise NTT, encoding, switching, and rescaling separately from the exact Lean identities. B168's measured shorter-prefix projection ends at Q0. A fair successor comparison needs both projection arms to hand off at the same provisioned Q6 and scale, with each actual key bank and input charged.

## Reproduction

Set `CHECKPOINT` to the pinned Stories260K checkpoint with SHA-256 `b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`. Run the optional independent finite oracle copied alongside this review from the repository root. The full fixture generator and native run are separate. The review used the independent finite oracle and reads of the existing raw native receipts.

```sh
python3 -B -m experiments.independent_attention_successor "$CHECKPOINT"
root="$PWD"
mkdir -p .check/b170-reproduction
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -B -m experiments.stories_attention_successor --checkpoint "$CHECKPOINT" \
  > .check/b170-reproduction/fixture.json
cd experiments/quantized
GOMAXPROCS=2 go test -p=2 -c -o "$root/.check/b170-reproduction/quantized.test"
env GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B154_B089="$root/benchmarks/batch-089-two-token-lut.json" \
  MOLLU_B154_B132="$root/benchmarks/batch-132-terminal-packed-attention-fixture.json" \
  MOLLU_B154_FIXTURE="$root/benchmarks/batch-154-projection-fixture.json" \
  MOLLU_B170_FIXTURE="$root/benchmarks/batch-170-residual-rms-fixture.json" \
  MOLLU_B170_MODE=profile MOLLU_B170_RECEIPT="$root/.check/b170-reproduction/profile.json" \
  "$root/.check/b170-reproduction/quantized.test" -test.run '^TestBatch170ProjectedResidualRMS$' -test.v -test.count=1
```

[Independent finite receipt](../../benchmarks/batch-170-independent-finite.json)
