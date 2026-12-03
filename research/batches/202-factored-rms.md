# Batch 202 · The fixed three-level inverse misses a guard checkpoint

Reject the factored degree-eight inverse for the existing B177 contract. It would remove one Q limb from the trained first block and reduce the composed serialized bank by a modeled **164,631,936 B (10.14%)**. The fixed fit missed the all-head inverse gate on a disjoint packet. Only a guard head failed. All released clear model checks still passed. Preserve composed B177 for the complete cut and shared P47 B168 for the terminal projection. [Frozen protocol](202-factored-rms-spec.md) · [Exact and numerical receipt](../../benchmarks/batch-202-factored-rms.json)

## Actual workload and rejection

The immutable fit uses the 32 B170 ordered token pairs and the disjoint warmup, with the actual eight fitted post-projection energy groups for each. These are 264 distinct pair/head entries. The packed B177 ring repeats them across their feature slots and replicas. The fit is a minimax search with independent degree-eight polynomials and a shared leading coefficient. The executable checks the archived P15 coefficients, inverse values, model weights, and holdout lineage before using this fit. No edge fixture or previous early-fold failure enters fitting. [B170 energy shape](170-projected-residual-rms.md) · [B177 complete workload](177-delayed-first-layer.md) · [B183 independent rosters](183-b179-holdout.md)

| Cohort | Pairs | Max inverse error, all heads | Max inverse error, head zero | Max fitted layer complex error |
| --- | ---: | ---: | ---: | ---: |
| B170 fit and warmup | 33 | 0.0000330112 | 0.0000330112 | 0.000159602 |
| B183 holdout A | 32 | 0.0001619624 | 0.0000399572 | 0.000161496 |
| B183 holdout B | 32 | **0.0028364733** | 0.0000677082 | 0.000311698 |
| Existing gates | | 0.0005 | 0.0005 | 0.002 |

At the first failed stage, pair `(414,192)`, head 3, has fitted energy `0.18753004186091812`. Its fit head ended below `0.172486`, so this is extrapolation within the existing public energy chart. Exact dyadic interpretation of the recorded coefficient parameters and inverse target gives error above `0.00283647331603`. The zero-guard gamma mask suppresses this head in the clear slot model. The replay applied the actual gamma, dense B174 affine maps, frozen complex-step SwiGLU and W2, and the encrypted graph's residual expression. All clear normalized, affine, fitted-layer and original-model gates pass. The original contract also requires the guard inverse check, so the fixed configuration stops before a CKKS pilot. Nothing here tests approximate suppression after native encoding or switching.

The finite witness method weighs nine distinct sites by inverse products of their differences. Applied to any degree-eight polynomial, the weighted sum extracts its leading coefficient. Subtracting two such sums from different heads annihilates a fit with a common lead. This certifies a lower bound of `3.3011196755e-5` on the examined fit packet and corroborates the numerical minimax value there. A ten-node divided difference also annihilates any head's degree-eight polynomial. The fixed held-out lower witnesses are below the gate. The exact rejection concerns the specific recorded fit and frozen guard contract. Other degree-eight fits on the full public domain remain open.

Independent verification reproduced the failed guard using a separate rational Clenshaw evaluation. It checked the source's all-head acceptance and head-zero gamma, the inverse and gamma scale relations, and all ten changed caps. The reviewer confirmed that the guard miss does not establish a decoded head-zero output miss or a general degree-eight obstruction.

## Charged depth and storage

Write each inverse polynomial as a signed product of eight linear factors after multiplying the shared energy coordinate by the eighth root of the absolute leading coefficient. Retag its scale by the inverse of that common factor. The constants are public per-slot root shifts. The seven ciphertext products form three balanced rescale rounds. This degree bound and algebra are exact. Root encoding, rounding, realized operation costs and noise await a native test for a qualifying profile. Standard CKKS rescaling and factored polynomial evaluation are established; the contribution here is the tested first-block scope and cost. [CKKS](https://eprint.iacr.org/2016/421) · [Prior CKKS polynomial scheduling](https://eprint.iacr.org/2020/1549) · [Lattigo v6.2.0 polynomial API](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial.go)

Delete original Q11 `17181442049`, and preserve the ordered MLP, normalization, energy and projection primes. For incoming energy scale \(S_z\) and common factor \(\kappa\), the modeled inverse scale is \((S_z/\kappa)^8/(q_{10}^4q_9^2q_8)\), about \(2^{34.001235}\) at Q7 for this fit. Adjust the public gamma plaintext scale so the normalization at Q6 would still have scale \(2^{34}\). This balance leaves the application output contract and Q0 reply unchanged. Provisioning the candidate would require fresh compatible keys on its ordered basis.

| Complete first-block arm | Archived native bank | Three-round forecast | Modeled saving |
| --- | ---: | ---: | ---: |
| Composed B177 | 1,624,303,966 B | 1,459,672,030 B | 164,631,936 B |
| Delayed shared B177 | 1,602,283,150 B | 1,438,699,822 B | 163,583,328 B |

The forecasts change nine of the 15 actual Galois caps and the relinearization cap. They keep the common identity entry. The six input ciphertexts save a modeled 3,145,824 wire bytes in either arm. The existing composed process CPU median is 5.393315 s on four diagnostic key blocks. There are no B202 timing or memory measurements, normalized security claim, or new fitted precision certificate. B164's rank-255 result remains a prepared comparator with a different input interface and unpriced private unary selection. [B177 raw and provisioned cap inventory](../../benchmarks/batch-177-delayed-first-layer-diagnostic-raw.json) · [B164 prepared factor control](164-rank-plateau.md)

## Reproduce

The frozen protocol is `a9f162ad8cc84e996a963059d1190ec04f6fde6b`, the source is `85c6c0a766ef6b4dd99f99b3ea740e414a798644`, and the receipt SHA-256 is `0aeac40353bec6a840d428ea005104276dc51022b7f8a0327d52a3b70a21ba05`. The checkpoint SHA-256 is `b0a507e7ad0f626624f17112325e66691f9076d622e1d3274d103d00299f2696`. This run used Apple M1 Max, macOS 27.2.1 arm64, Python 3.12.0, NumPy 2.3.5, SciPy 1.18.1 and one allocated CPU. The candidate fit has no random seed or cryptographic draws. Checkpoint-bound replay passed without invoking the optimizer.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
b202_checkpoint=../prune-fhe/build/session-v2/assets/stories260K.bin
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  --with 'scipy==1.18.1' python -B -m experiments.stories_b202_factored_rms \
  --checkpoint "$b202_checkpoint"
uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.stories_b202_factored_rms \
  --checkpoint "$b202_checkpoint" --verify benchmarks/batch-202-factored-rms.json
```

A prospectively reviewed successor could derive an inverse specification from its actual head-zero consumer while keeping all-slot energy and post-gamma guard checks and the original released accuracy gates. Its first discriminating test is the paid lower-prefix, all-slot post-gamma differential under native encoding. This batch preserves the earlier gate.
