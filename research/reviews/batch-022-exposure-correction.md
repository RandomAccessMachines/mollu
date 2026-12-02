# Batch 022 exposure and estimator correction

The corrected screening receipt derives its basis and row inventory from the Go campaign records. Those records supply the exact integer primes, target-secret weights, coefficient row counts, orientation, and hashes. The replay checks key closure and caps in every recorded draw. It retains each deployment's released keys for both secret families, including Galois relationships and cap lineage, and records the evidence hash for the original campaign. The original Batch 022 receipt is historical. [Corrected screening receipt](../../benchmarks/batch-022-lattice-security-corrected.json) · [B016 confirmation](../../benchmarks/batch-016-frozen-confirmation/campaign.json) · [B016 same-return replay](../../benchmarks/batch-016-mixed-one-p-retry-interference/campaign.json) · [B017 capping](../../benchmarks/batch-017-capped-key-prefix/campaign.json)

| Profile | `log₂(QP)` | Local raw bits | Adjusted bits | Screening disposition |
| --- | ---: | ---: | ---: | --- |
| Historical two35 switch | 852.000001 | 132.93 | 130.63 | Above local screening band |
| Native dense target | 838.000266 | 135.26 | 132.96 | Above local screening band |
| Asymmetric grouped and mixed dense target | 857.585230 | 132.05 | 129.75 | Borderline |
| Low sparse bridge target | 96.000002 | 130.74 | 128.44 | Borderline, local MITM hybrid |

The historical two35 experiment used `P = [34357116929, 34356068353]`. Its public fixture seeds determine trial keys and masks, so its screening costs describe the nominal law and geometry. Later grouped and mixed deployments use `P = [72057594038321153, 786433]` for their asymmetric banks. The dense-to-sparse key exposes a sparse-target row over `Q₀P₀`. The return direction targets the dense secret. The native and asymmetric confirmation arms deploy a single aggregate return row with the sum of 17 or 14 independent bounded Gaussian errors, respectively. The aggregate's constituent rows are absent from the deployment. One-P return in the later mixed arm moves this exposure to the native basis. These differences and the independent, uniform mask model for original rows remain visible in the inventory. The inventory lists exposures per deployed worker. The trusted experiment issuer handles material across arms, including projection parents.

The published uniform-ternary Category 128 reference moduli are 106, 214, 430 and 868 bits over degrees 4096, 8192, 16384 and 32768. Repeating the unchanged nominal `σ = 3.19` local model gives offsets of +3.97, +2.93, +2.76 and +2.30 bits relative to the category label. The published entries are modulus ceilings. The local offset remains a heuristic triage adjustment. The degree-32768 adjustment is unchanged. [Bossuat et al., Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

On the realized low sparse bridge, the local primal and dual success conditions both fail at the 3000-block search endpoint. Each now returns an unavailable status without a cost. The feasible modeled MITM-hybrid minimum is unchanged. Its generic scalar model does not resolve attacks that exploit the cyclotomic ring. [Hou–Jiang, ring-aware decoding](https://eprint.iacr.org/2026/366)

## Pinned external ordinary-LWE check

SageMath 10.8 ran the pinned estimator `67e4e7d7f658b572128c22698a0fb6226e1e8358` on macOS ARM64 with Python 3.12.16 and SciPy 1.16.3. The experiment used `RC.MATZOV` with GSA for the primal attacks, one thread per numeric runtime, and a fixed budget of 15 seconds per attack and 60 seconds per profile. The `SparseBinomial(1, H, N)` target law has exactly `H` uniformly located nonzero coordinates with independent signs. The nominal `σ = 3.2` error model uses the declared rounded support `[-19, 19]`. The cost routines use distribution moments and scalar independence assumptions. The sample limit counts `N` coefficients per ordinary-error row at the selected single basis and excludes the aggregate return. Thus the samples are a model of the issued rows, with ring and related-payload dependencies outside it. [Estimator pin](https://github.com/malb/lattice-estimator/tree/67e4e7d7f658b572128c22698a0fb6226e1e8358) · [Raw results and exact inputs](../../benchmarks/batch-022-external-sage.json)

| Unknown target | Ordinary-error rows | Modeled scalar samples | uSVP log₂(rop) | BDD log₂(rop) | Direct dual | MATZOV dual hybrid |
| --- | ---: | ---: | ---: | ---: | --- | --- |
| Native dense, H=16384 | 442 | 14,483,456 | 132.7610 | 132.7548 | Unsupported | Timed out |
| Asymmetric grouped dense, H=16384 | 98 | 3,211,264 | 129.6910 | 129.4761 | Unsupported | Timed out |
| Asymmetric mixed dense, H=16384 | 84 | 2,752,512 | 129.6910 | 129.4761 | Unsupported | Timed out |
| Sparse low bridge, H=32 | 1 | 32,768 | Unavailable | Unavailable | Unsupported | Unavailable |

The two asymmetric profiles use seven and six grouped keys, respectively. Their returned primal costs agree at these sample limits. The direct dual implementation rejects this distribution class. The other sparse calls returned infinite modeled costs and supply no usable finite estimate. The sparse ring-aware assessment remains open. The finite dense costs apply to particular ordinary-LWE estimators. Related-key payloads, multi-basis exposures, the aggregate law and the dense↔sparse cycle still require joint analysis. `acyclic_hybrid_peeling` composes assumed per-step probability bounds. The separate graph lemmas establish why strict forward peeling cannot order this cycle. [Lean statements](../../Mollu/KeyGraphSecurity.lean)

Independent review checked the Bossuat transcription, repeated the exposure replay and scanned block sizes 2 through 3000 to confirm the selected local primal and dual results. It also identified the distinction between 98 grouped and 84 mixed ordinary rows that prompted the separate mixed estimate.

## Reproduction

```sh
python3 -m experiments.lattice_security_audit --check
python3 -m unittest -v experiments.test_security_exposure

estimator_root="$PWD/../prune-fhe/build/session-v2/estimator"
mkdir -p .check/b022-sage
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 \
  DOT_SAGE="$PWD/.check/b022-sage" \
  "$estimator_root/bin/micromamba" run --prefix "$estimator_root/sage" \
  python -B -m experiments.lattice_security_external "$estimator_root/lattice-estimator"
```
