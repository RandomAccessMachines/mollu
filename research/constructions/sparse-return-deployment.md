# Fixed-prefix one-row sparse return

Batch 014 deploys sparse encapsulation's repeated-digit return with one stored evaluation row. The evaluator process receives the aggregate alone, which tests deployment beyond the previously demonstrated same-bank preaggregation. Each alternative has its own independently launched process. The same-bank comparison keeps the low ciphertext, partition, realized keys, lift and exact centered lowering fixed. [Frozen protocol](../batches/014-one-row-return-spec.md)

## Identity and exact arithmetic

In the full basis let $E_j=(b_j,a_j)$, with phase $Pg_jt+\eta_j$ under the dense target $s$. The currently active group idempotents sum to one. For the single shared sparse-mask lift $D$, distributivity gives $\sum_j DE_j=D\sum_jE_j$ componentwise. This specializes the standard affine left-multiplication phase identity. It eliminates work only because the operation consumes the same digit at every row. [Affine phase identity](../../Mollu/Phase.lean)

For $X=(X_0,X_1)=D\sum_jE_j$, let $\rho_i=\mathrm{center}_P(X_i)$ coefficientwise. The lowered output together with the lifted body $B$ has phase
$$
B+Dt+\frac{D\eta-\rho_0-\rho_1s}{P}\pmod Q,\qquad \eta=\sum_j\eta_j.
$$
The division is integral because the signal term is a multiple of $P$ and the $X_i$ and $\rho_i$ agree modulo $P$. One independently sampled row with phase $Pt+\eta$ satisfies the same equation with a single error draw. Before reducing modulo Q the infinity norm of the last summand is bounded by
$$
\frac{\lVert D\rVert_\infty\lVert\eta\rVert_1+\lfloor P/2\rfloor(1+\lVert s\rVert_1)}{P}.
$$
The bound uses the exact negacyclic multiplication norm inequality and no independence assumption on evaluated inputs.

The issuer assigns each row its corresponding Q-limb signal and generates uniform full QP masks and discrete Gaussian errors using the pinned Lattigo zero encryptor. It streams through the rows one at a time. The evaluator checks the serialized full Q/P basis, row count, active group endpoints, and residue dimensions. The tested Q-prefix endpoint set for the asymmetric bank is $[2,4,6,7,8,9,10,11,12,13,14,15,16,17]$. A lower-prefix consumer may omit some rows. For instance, with P=13 a body contribution of six lowers to zero. Adding the unit noise of a subsequently omitted row changes the centered quotient to one. The implementation requires the entire declared basis. [Issuer and evaluator](../../experiments/ckks/sparse_return_test.go) · [Loading and separate-process deployment](../../experiments/ckks/sparse_return_campaign_test.go)

The small encrypted test computes the pre-lowering dot product independently and checks QP component equality. After the same exact lowering and body addition, it checks ciphertext equality and all decrypted Q limbs. The oracle reconstructs the signed P remainders by arbitrary-precision weighted CRT and evaluates the numerator by independent exact integer negacyclic convolution. It tests the pinned low body/mask midpoint difference, P-side midpoint boundaries, and a smaller-prefix counterexample. For full degree, the campaign checks the same-bank outputs using serialized ciphertext digests and all measured phase residuals using the exact bound. The experiment leaves a machine-checked backend proof open.

## Comparator scope

The fixed N32768 fixture uses 128 complex slots, a level-zero sparse input after ScaleDown and the same low bridge, and output at full Q level 16 and scale $2^{47}$ before Trace. Original-bank and one-row comparators use one prepared lift and exact centered lowering in both auxiliary bases. The one-prime control also stores one summed row. The two-prime aggregate stops this return at the same declared coefficient phase and metadata. Its output error is measured against the natural lifted phase before Trace. Later refresh stage and projection error belong to the separate full hybrid study.

The original full-ring comparison used commit `838c5a0`. The stronger repeat uses commit `f6e8efa` and Lattigo's lazy Montgomery accumulation with one final reduction under checked limb overflow margins for the original bank. At degree 32768, the two-prime path uses 76 forward/inverse limb transforms, 23 MiB of explicit residue scratch, and an 8.5 MiB output. Both runs use sixteen timed pairs in four independent key blocks, with all arms occupying each chronological position once. The optimized one-prime return uses 73 limb transforms and 22.25 MiB of explicit scratch.

## Full-ring deployment results

Apple M1 Max, macOS 27.2.1 build 26B131, Go 1.25.2, Lattigo v6.2.0. All children ran serially with GOMAXPROCS=2 and GOMEMLIMIT=768MiB. The initial campaign took 12.46 s wall time. The stronger repeat took 12.32 s. These campaign runtimes include key preparation, file I/O, diagnostics and subprocess setup. The table reports the stronger repeat, with CPU times in milliseconds and memory in MiB.

| Return only | Online median | Key load median | Serialized key | Post-GC key heap delta | Worker peak RSS through online | Phase error median / maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Fourteen rows, lazy | 44.068 | 33.119 | 133.005 | 133.016 | 194.133 | 159.5 / 191 |
| Two-prime exact aggregate | 31.708 | 2.469 | 9.501 | 9.504 | 70.586 | 159.5 / 191 |
| Two-prime fresh row | 31.887 | 2.370 | 9.501 | 9.504 | 70.609 | 156.5 / 176 |
| Optimized one-prime aggregate | 28.590 | 2.244 | 9.001 | 9.004 | 68.219 | 1512 / 1709 |

The raw retained coefficient payload is exactly 133 MiB for the original two-prime bank and 9.5 MiB for one row. The heap delta and process high-water mark corroborate a narrower return-only deployment footprint using separate processes and no original bank in the aggregate worker. Process peak RSS includes inputs, the allocator, ring tables, the loaded key, all setup and two warmups. It is separate from raw key payload and full-bootstrap memory. All arms allocated a median 784 bytes per online sample and observed zero GC cycles during online timing.

The exact aggregate beat the lazy baseline in all sixteen paired observations, with median latency ratio 0.719195 and empirical IQR 0.715901–0.728952. The median paired difference was −12.389 ms. Key-block medians are 0.716319, 0.719195, 0.712469 and 0.730283. The median ratio is 0.718240 when the aggregate subprocess runs before the original and 0.728980 when it runs after, with eight observations and two independent key draws in each stratum. The first run with canonical per-row reduction gave a stronger 0.655840 ratio, so lazy accumulation reduces the size of the observed improvement. The same-bank deployed outputs were byte-identical on all sixteen inputs in each run. [Raw repeat](../../benchmarks/batch-014-sparse-return-lazy-baseline.json) · [Repeat summary](../../benchmarks/batch-014-sparse-return-lazy-summary.json) · [Original run](../../benchmarks/batch-014-sparse-return-deployment.json) · [Original summary](../../benchmarks/batch-014-sparse-return-summary.json)

In the repeat the streamed issuer generated and inserted signals into fourteen rows in a median 237.36 ms, then spent 7.08 ms in total adding them and 2.92 ms serializing the sum. Writing the original bank itself took 38.27 ms in the paired fixture and is unnecessary for aggregate-only issuance. The issuer retains an explicit 9.5 MiB reusable row and a 9.5 MiB accumulated row, along with the key generator and signal buffers. A one-row independent draw needed 18.50 ms generation and 3.06 ms serialization. One-prime aggregate issuance took 277.17 ms for its seventeen rows, 8.06 ms summing and 3.14 ms writing the compact key. These offline timings exclude generation of the common underlying secrets and low key.

Fresh asymmetric issuance reduced the median row error L1 from 313,968 to 83,399.5 across four draws. The upper bound for $\lVert D\eta\rVert_\infty/P$ is below 0.101 coefficient units for all sampled asymmetric aggregates and below 0.027 for fresh rows. These values use $\lVert D\rVert_\infty\le32768(q_0-1)/2$. The observed coefficient error near 160 is dominated by the two centered remainders. The small fresh-row median advantage in the repeat reversed in the initial run, where aggregate and fresh medians were 157.5 and 158. A precision gain from fresh asymmetric issuance is inconclusive. Online costs overlap because the evaluation kernels are identical. The sampled generation cost reduction is a positive result under the fresh row's different distribution.

The equivalently optimized one-prime aggregate was faster in all sixteen compared observations. The two-prime to one-prime median ratio was 1.107563. The one-prime key also uses one fewer prime limb. Its coefficient phase residual is substantially larger for the higher row-noise-to-P ratio. These are different bases and evaluation-key transcripts. The experiment establishes a return cost and sampled pre-Trace error tradeoff. A whole-bootstrap security- and precision-matched deployment ranking remains open.

## Reproduce

Seed policy uses the fixed public waveform from the asymmetric refresh, a deterministic Williams order, and independently sampled Lattigo CSPRNG keys and ciphertexts. The raw artifact records the exact Q/P integers, active endpoints, process position, ciphertext input identities, return bounds, memory and timing. For the canonical reduction run use the code at the original measurement commit identified above.

~~~sh
cd experiments/ckks
GOMAXPROCS=2 go test -p=2 -count=1 \
  -run '^TestSparseReturn(Exact|CenterAndPrefixLimits|DeploymentSmall)$' -v .
GOMAXPROCS=2 GOMEMLIMIT=768MiB \
  MOLLU_SPARSE_RETURN_REPORT=/tmp/sparse-return-repeat.json \
  go test -p=2 -count=1 -run '^TestSparseReturnDeploymentReference$' -timeout=180s -v .
cd ../..
python3.12 experiments/sparse_return_analysis.py /tmp/sparse-return-repeat.json
~~~

## Joint transcript and decision

The benchmark samples a dense weight-16384 ternary secret and a sparse weight-32 ternary secret. The reused low key's one row encrypts the dense source under the sparse target at $q_0p_0$. The high return encrypts sparse data under the dense target. Individual full-basis masks are uniform and independent of their errors under the fixed secrets. The configured sampler is the default discrete Gaussian with sigma 3.2 and bound 19.2. The fourteen-row release exposes individual $Pg_jt+\eta_j$ messages. The aggregate-only release exposes one deterministic function of that bank, with independent-mask sum uniform and a fourteen-fold convolution of the row error law. The direct row exposes one $Pt+\eta$ encryption at the same basis with the base law. Conditional on fixed secrets and other independently generated material, adding thirteen independent samples of the base error to the fresh body simulates the aggregate's distribution. For the optimized one-prime control the basis is $QP_0$ and the corresponding sum contains seventeen errors. The low and high keys still form a related-key cycle. No independent-sample estimator covers the resulting KDM transcript. If manufacturing both stock and fresh variants and exposing both, count both. The return experiments expose the selected arm alone to its worker. [Prior joint-transcript analysis](../literature/bridge-and-decomposition.md#exact-catalog-and-security-boundaries)

Adopt fixed-prefix deterministic aggregate-only return as the implementation-level improvement and keep both compact basis options. Fresh direct issuance lowers key processing cost and changes the transcript. Keep it as an optional variant pending matched full-circuit evidence, since the scoped results yield no dependable projected precision advantage. Pinned native Lattigo's only online reader of the sparse-to-dense key is its ModUp return. Its constructor also checks whether this native field is present for nonzero sparse weight, so the serialized one-row experiment uses a specialized entry point and the stock field should not be transparently replaced. Trace, rotations and the rest of the hybrid have their own keys.

The collapse is distributivity, and the fresh row is one-digit large-P switching on a constrained raised mask. Bossuat, Troncoso-Pastoriza and Hubaux supply the sparse encapsulation interface. Yan et al. use restricted input size to enable a related GHS switch and fold it into their first transform. Poulpy v0.10.0 also documents a one-row sparse-exit window for its torus layout. Those techniques limit any novelty claim here to checked implementation and deployment measurements against the pinned RNS baseline. The next discriminating return-specific experiment, if required for an actual deployment choice, uses a fresh row at $P_0$ and repeated full projection with the same accuracy contract. [Sparse encapsulation](https://eprint.iacr.org/2022/024) · [LCR+AKS](https://eprint.iacr.org/2025/1403) · [Poulpy](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation) · [Native return consumer](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L669)
