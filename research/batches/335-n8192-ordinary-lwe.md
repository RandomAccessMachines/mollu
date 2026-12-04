# B335 ordinary-LWE screening of the B322 classifier win

The selected ordinary-LWE estimates do not attribute BGV's B322 speed advantage to a weaker profile in the large-sample surrogate. For the actual B321 and B319 parameters, the lowest completed estimate is 186.573 log₂(rop) for BGV and 128.507 for sparse CI-CKKS. Using the 64 independent coefficient samples gives no finite estimate for either profile in either selected attack. The B322 result remains a measured comparison of concrete profiles, with 41.49% less paired wall time and 30.10% fewer serialized bytes on this classifier. Matched ring-level security and performance remain open. [B322 measurement](322-classifier-n8192-live-square.md) · [Frozen screen](335-n8192-ordinary-lwe-spec.md) · [Estimator receipt](../../benchmarks/batch-335-n8192-ordinary-lwe.json)

| Realized profile | log₂ Q | 64 independent coefficient rows, uSVP / dual | 524,288-row IID surrogate, uSVP / dual |
|---|---:|---:|---:|
| B321 smaller-message BGV | 152.071869 | No finite cost / no finite cost | 186.573 / 188.176 |
| B319 sparse CI-CKKS | 213.896582 | No finite cost / no finite cost | 128.507 / 129.834 |

The finite costs use the classical MATZOV reduction model and a GSA shape for primal uSVP. Direct dual uses its 0.99 target and selects 8,140 and 8,186 modeled samples, respectively, inside the expanded cap. The two minima differ by 58.066 log₂ operations in this fixed surrogate. The four sample-limited results return infinite cost within the pinned estimators. That supplies no security lower bound. All eight processes returned within the frozen 18-second per-attack limit. This screen does not cover BDD, hybrid attacks, or algebraic attacks on either structured ring. [Pinned Lattice Estimator](https://github.com/malb/lattice-estimator/tree/67e4e7d7f658b572128c22698a0fb6226e1e8358)

Both profiles expose 64 symmetric input masks at full Q per fresh secret. The public binding checked the archived B319 and B321 native qualifications, the actual full-Q frame geometry and all 72 unique sample and warmup contexts in B322. The source instantiates the encryptor directly with a symmetric secret. P and the evaluation-key bank are empty. Server replies are deterministic computations on the input ciphertexts and add no independently issued ring samples. [B319 profile](319-ci-n8192-native.md) · [B321 profile](321-bgv-native-sparse.md) · [Native issuer](../../experiments/quantized/two_stage_b322_n8192_live_square_test.go)

In the known-message model, subtract the input encoding before extracting the constant equation of each mask. Its coefficient vector is the signed negacyclic reversal for standard BGV and uses doubling of the nonconstant coordinates in the CI basis. Both maps are invertible at the odd Q. Sparse message slots leave 8,192 secret coordinates. The one-coefficient projection uses independent masks across the 64 encryptions. The expanded model instead counts all rows of each ring multiplication as independent. The actual rows share those same 64 masks. The nominal IID uniform ternary estimate matches the native probabilistic ternary sampler and preserves random Hamming weight. Gaussian sigma 3.2 and coefficient support [−19,19] are estimator parameters for the rounded bounded sampler. They do not recover the exact discrete law. [B314 coefficient identities](314-security-fairness-scout.md) · [Kim and Song, CI ring](https://eprint.iacr.org/2018/952) · [HE security guidelines](https://cic.iacr.org/p/1/4/26/pdf)

The favorable generic surrogate does not certify either ring transcript. Keep the B321 codec selected for the admitted classifier configuration and retain both measured controls. An equal-security comparison needs an applicable treatment of the correlated ring samples and then qualified profiles under that shared criterion. Circuit privacy and release against an active peer remain outside the screen.

The estimator ran on macOS 27.2.1 arm64 with SageMath 10.8, Python 3.12.16 and SciPy 1.16.3. The one-CPU cooperative lease was `f7a1698f-2621-42ea-a2ea-713ce504f12f`. Runtime caches were assigned to local scratch. The ordinary-profile replay recomputes the public binding and checks result statuses without invoking Sage.

```sh
python3.12 -B -S -m experiments.b335_lwe_screen --verify
```

From the Mollu root with the existing local Prune environment, rerun the estimator with these settings.

```sh
estimator_root="$PWD/../prune-fhe/build/session-v2/estimator"
screen_dir="$PWD/.check/b335"
mkdir -p "$screen_dir"/{sage,mamba,xdg,mpl}
python3.12 -B tools/research_resources.py run --owner mollu-b335-lwe --kind estimation \
  --cpu 1 --ram-mib 2600 --scratch-path . --wait-seconds 60 -- \
  env PYTHONDONTWRITEBYTECODE=1 GIT_OPTIONAL_LOCKS=0 DOT_SAGE="$screen_dir/sage" \
  MAMBA_ROOT_PREFIX="$screen_dir/mamba" XDG_CACHE_HOME="$screen_dir/xdg" MPLCONFIGDIR="$screen_dir/mpl" \
  OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  "$estimator_root/bin/micromamba" run --prefix "$estimator_root/sage" \
  python -B -m experiments.b335_lwe_screen "$estimator_root/lattice-estimator" \
  > "$screen_dir/ordinary-lwe.json"
```
