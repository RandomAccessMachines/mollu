# Ordinary-LWE screening for the Batch 241 request profiles

The defensive estimator run consumes the exact public B241
campaign at source `3e0adc599e536b26d90309fb5ec04215ff22e032`.
It verifies the ordered ring moduli, no auxiliary basis, declared
samplers and empty evaluation-key inventory across twelve blocks.
Each standard negacyclic ring has degree 4,096. The native client
samples a symmetric secret for its block and sends 64 ciphertexts
at full Q per request. The public evaluation and pack use no
rotation, relinearization or bridge keys.
[Bound input](../../benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d/campaign.json) ·
[Driver](../../experiments/b241_lwe_screen.py)

| Profile | Actual log₂ Q | Primal uSVP | Primal BDD | Direct dual |
| --- | ---: | ---: | ---: | ---: |
| Late-drop BGV | 106.000000 | 129.413 | 128.913 | 131.018 |
| Packed standard CKKS | 105.979435 | 129.418 | 128.926 | 131.018 |
| Early-drop packed BGV | 99.987980 | 137.736 | 137.232 | 139.320 |

Attack costs are log₂ operations in the corresponding classical
model. Both sample caps gave the same completed values. The lower
completed estimate for early BGV exceeds standard's by 8.306 bits
in this fixed surrogate. All six hybrid-dual searches timed out.
The table gives attack-cost observations for an ordinary LWE model.
Ring-sample dependencies, other attacks, matched security and
client or server release privacy remain open.
[Raw estimator receipt](../../benchmarks/batch-241-early-bgv-transaction/ordinary-lwe.json)

The model treats 262,144 and 524,288 coefficient equations from
one and two requests as independent scalar samples. Equations
within a ring ciphertext actually share a rotated mask. A fixed
coefficient from each ring ciphertext gives 64 or 128 independent
mask rows. The supplied estimates use the expanded surrogate.
The campaign's extrema warmup would give a third request under
each block key if observed. The native target secret is modeled by
IID `ND.Uniform(-1,1,n=4096)`, with variance 2/3. The bounded
Gaussian uses nominal standard deviation 3.2 and support
`[-19,19]`. The guidelines' Table 5.2 is a category reference under
its own error and attack models.
[HE Security Guidelines, §5.1](https://cic.iacr.org/p/1/4/26/pdf) ·
[Pinned Lattigo sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_ternary.go)

The screen ran on macOS ARM64, SageMath 10.8, Python 3.12.16
and SciPy 1.16.3, with one CPU and a nine-second limit per attack.
It used `RC.MATZOV` and GSA for primal shapes. The clean local
estimator commit is `67e4e7d7f658b572128c22698a0fb6226e1e8358`.
The raw SHA-256 is `fc1e9659129b5bc3dd0a2baaf70730d5dbf9f7dd4fb79bc3ad2da20aed912e60`.
The ordinary repository gate does not require this local Sage
installation. The archived profile binding was checked separately.
[Pinned estimator](https://github.com/malb/lattice-estimator/tree/67e4e7d7f658b572128c22698a0fb6226e1e8358) ·
[Independent review](batch-241-lwe-screen-independent.md)

The published driver additionally requires the exact eligible
campaign SHA-256 and calls the expanded equations signed
negacyclic coefficient rows. The original result receipt is
preserved verbatim. The public digest check accepts the archived
input and rejects a stale identifier and a consistently changed Q.

```sh
estimator_root="$PWD/../prune-fhe/build/session-v2/estimator"
screen_dir="$PWD/.check/b241/screen-replay"
bundle=benchmarks/batch-241-early-bgv-transaction/68ff6813-6a74-4f11-a83c-c1d999a17e5d
mkdir -p "$screen_dir/sage"
python3 tools/research_resources.py run --owner b241-lwe --kind estimation \
  --cpu 1 --ram-mib 2800 --scratch-mib 128 --wait-seconds 60 -- \
  env OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  NUMEXPR_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 DOT_SAGE="$screen_dir/sage" \
  "$estimator_root/bin/micromamba" run --prefix "$estimator_root/sage" \
  python -B -m experiments.b241_lwe_screen "$bundle/campaign.json" \
  "$estimator_root/lattice-estimator" > "$screen_dir/ordinary-lwe.json"
```
