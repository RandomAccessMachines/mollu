# Asymmetric auxiliary bases for sparse CKKS refresh

Batch 014 controls the exact pre-Trace ciphertext and replaces the generic
Trace stage, including a two-cycle test of the actual upstream hybrid. The
current return-only deployment comparator is the optimized lazy original
bank against a single resident aggregate. [Controlled Trace](controlled-trace.md) · [Return evidence](sparse-return-deployment.md)

## Abstract

With the same low dense-to-sparse key, three asymmetric auxiliary bases reduce the sampled error of the specialized sparse-to-dense ModUp return. Their stock full refresh fails first at the generic Trace automorphisms. At $N=32768$, a fresh grouped return at each asymmetric basis delivers a ciphertext that refreshes successfully with the native one-56 Trace and suffix. The hybrid leaves two application levels at the original scale after a fixed 128-slot projection. The shared digit of the specialized return also permits exact preaggregation of the original gadget rows.

## Construction and inputs

The experiment starts from the pinned Lattigo v6.2.0 `N15QP880H16384H32` sparse-secret encapsulation family. It uses a four-prime residual chain, two 52-bit CtS stages, and three 35-bit StC stages. The sample fixes a fresh main ternary key of weight $N/2=16384$, a fresh ternary ephemeral key of weight 32, and one encryption of a bounded nonconstant complex vector in 128 slots. Key generation shares the realized low key and independently samples each full-basis key at its declared basis. The small-ring control uses $N=256$, main weight 128, and 32 complex slots. The raw measurements contain the exact ordered 17-prime $Q$. [Measurement JSON](../../benchmarks/batch-011-asymmetric-refresh.json), [Bossuat, Troncoso-Pastoriza and Hubaux, ACNS 2022](https://eprint.iacr.org/2022/024), [pinned parameter family](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/default_parameters.go#L174-L198).

$P_0=72057594038321153$ is common and has integer bit length 57. For the asymmetric candidates, $P_1$ is 269221889, 17367041, or 786433, of bit lengths 29, 25, and 20. The Go primality check is within the deterministic sub-$2^{64}$ range. All actual primes are disjoint within each basis and satisfy $p\equiv1\pmod{65536}$, which also covers the degree-256 checks. Profile names in JSON use the approximate auxiliary sizes.

| $P_1$ | $\log_2 P$ | $\log_2(QP)$ | Native return rows | Fresh grouped return rows |
|---:|---:|---:|---:|---:|
| omitted | 56.0000 | 838.0003 | 17 |  |
| 269221889 | 84.0042 | 866.0045 | 9 | 14 |
| 17367041 | 80.0498 | 862.0501 | 9 | 14 |
| 786433 | 75.5850 | 857.5852 | 9 | 14 |

At every profile the dense-to-sparse switch has levels $(0,0)$ and uses $(Q_0,P_0)$. The native sparse-to-dense return has levels $(16,0)$ or $(16,1)$. Stock generic switching pairs contiguous $Q$ primes when $|P|=2$. The sufficient digit-size screen $Q_G\le\lfloor P/4\rfloor$ rejects up to five native groups per asymmetric layout, with rejections at 10 of 17 active $Q$ prefixes. The end-exclusive grouped layout $[2,4,6,7,\dots,17]$ meets the screen at all 17 prefixes for each asymmetric basis. The low switch passes the screen with $P_0$ alone. Eight one-56 groups exceed the screen at the full prefix even though the one-56 refresh meets sampled correctness. [Lattigo encapsulation keys](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/keys.go#L95-L139), [RNS gadget size](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/params.go#L543-L550), [prior grouped-switch model](rns-partitions.md).

## Exact return identity and limits

At input level 0 and scale $2^{31}$, ScaleDown multiplies the ciphertext and scale by two. At $Q_0$, let $b,a$ be the coefficient-domain body and mask of the low sparse-secret ciphertext. Lattigo lifts $b$ using the negative representative at $b=\lfloor Q_0/2\rfloor$, and lifts $a$ using the positive representative at the same midpoint. Let $\tilde b,\tilde a$ denote these two lifts scaled by $2^{15}$. ModUp targets scale $2^{47}$ under message ratio 256. The intended raised phase is $\tilde b+\tilde a s_{\mathrm{sparse}}$ modulo $Q$. Plaintext Trace projects that phase onto coefficient indices divisible by $N/(2n)$ for $n$ complex slots. For the main sample the gap is 128 and the native Trace executes seven automorphisms. [Lattigo ModUp branches](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L616-L770), [Lattigo Trace](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go#L36-L109).

In $R_{QP}^2$, the native return feeds $D=\tilde a$ to every row $E_j$. Distributivity gives $\sum_j D E_j=D(\sum_j E_j)$. Equality of the pre-lowering pair gives equality after the same deterministic basis reduction and addition of $\tilde b$. This condition concerns equal online digits. The original row masks and errors retain their individual randomness. For generic rotations the digits vary. Even with two scalar rows $E_0=E_1=1$ over $\mathbb{Z}/17$, digits 2 and 3 give dot product 5 and using 2 for both gives 4. A fresh grouped bank partitions the $Q$ limbs of the payload and independently samples its rows. Its aggregate has phase $P s_{\mathrm{sparse}}+\sum_j\eta_j$ with its own errors. [Pinned hoisted gadget product](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go#L348-L454).

For exact centered lowering of the two components, write $\rho_0,\rho_1$ for their centered residues modulo $P$. With destination secret $s$, gadget digits $d_j$, and row errors $\eta_j$, the phase error is the reduction modulo $Q$ of the integer polynomial
$$
\frac{\sum_j d_j\eta_j-\rho_0-\rho_1s}{P}.
$$
The numerator vanishes coefficientwise modulo $P$ because all row payloads vanish there. Centered reduction modulo $Q$ can only reduce the coefficient norm. Thus the phase error is bounded by $\sum_j \|d_j\|_\infty\|\eta_j\|_1/P+(1+\|s\|_1)/2$. The specialized return uses $\|D\|_\infty\le 2^{15}\lceil Q_0/2\rceil$ independent of the high group moduli. Generic Trace and other operations use their actual group digit sizes. This argument concerns deterministic switching. A distributional CKKS error bound and failure probability remain open. The protocol froze the identity, signed conventions, and pass threshold before the experiment. [Frozen specification](asymmetric-refresh-spec.md), [bridge implementation](../../experiments/ckks/asymmetric_bridge_test.go).

## Comparative evidence

At $N=32768$, both components of the accumulator agree after modular canonicalization for same-bank preaggregation at every basis. Exact and native lowering agree on the resulting ciphertexts. The independent lift, return, and Trace give the same ciphertext as stock ModUp. This comparison checks the exact coefficient-domain target over all active limbs. The norm of the clear projected phase is about $1.80\cdot10^{17}$ for the sample. The residuals below subtract this intentional phase, including its quotient multiples. The observed low-switch residual was 7 for the shared low key and ciphertext.

| $P_1$ | Native return residual | Native Trace residual | Native refresh error | Native projection error | Fresh grouped return residual | Hybrid projection error |
|---:|---:|---:|---:|---:|---:|---:|
| omitted | 1,471 | 59,271 | $7.14\cdot10^{-7}$ | $6.88\cdot10^{-7}$ |  |  |
| 269221889 | 148 | $4.54\cdot10^{12}$ | 3.06 | 1.65 | 162 | $7.88\cdot10^{-7}$ |
| 17367041 | 154 | $7.30\cdot10^{13}$ | 46.54 | 24.02 | 162 | $7.40\cdot10^{-7}$ |
| 786433 | 146 | $1.61\cdot10^{15}$ | $6.09\cdot10^7$ | $2.18\cdot10^7$ | 154 | $7.55\cdot10^{-7}$ |

All paths execute all phases and reach the intended scale and level. ModUp reaches level 16 at $2^{47}$, CtS reaches level 14 at that scale, EvalMod reaches level 6 and sets scale $2^{31}$, and StC leaves level 3. The projection uses a native hoisted transform with offsets 0 and 64 followed by rescaling to level 2 at $2^{31}$. Error is maximum absolute complex slot error. The three native asymmetric refreshes fail the predeclared $2\cdot10^{-4}$ projection tolerance, while the native one-56 control and all three hybrids pass. The small-ring suite reproduces the failure stage and hybrid success at 32 slots. The exact checks require identical canonicalized accumulators, lowering outputs, and independent ModUp ciphertexts. The raw native outcome labels distinguish a finite precision failure from an unexpected execution or reference error. Labels on the archived measurements are derived from their existing outcomes.

CtS emits a single repacked ciphertext with both spatial halves. To inspect the EvalMod input, the test widens the decrypted plaintext metadata by one column bit and retags its scale to $2^{55}$, matching EvalMod's scale interpretation. The eight-level cosine mode has degree 30, three double angles, no inverse polynomial, and $K=16$. In every sampled native asymmetric failure, $\|K\operatorname{Re} z\|_\infty<5.001$. The imaginary residual norms were $4.05\cdot10^{-5},6.18\cdot10^{-4},1.55\cdot10^{-2}$, versus $6.08\cdot10^{-13}$ for the control. A test on the maximum real coordinate alone would miss these failures. The first large measured discrepancy is in Trace. Later generic switching and EvalMod can contribute additional error. [Pinned EvalMod implementation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/mod1/mod1_evaluator.go#L28-L154), [stage runner](../../experiments/ckks/asymmetric_refresh_test.go).

## Two consecutive refresh and projection cycles

A separate 128-slot fixture repeats the native one-56 path and the hybrid using the smallest tested auxiliary basis $P_0\cdot786433$. It uses an independently drawn main secret, ephemeral secret, evaluation-key set, and fresh encryption of the same public test vector. The two arms share that initial ciphertext and common keys. Each arm feeds its own level-2 output back into the next cycle, dropping two unused $Q$ limbs without rescaling to re-enter the level-0 contract at $2^{31}$. Both paths reuse their own return keys and the same native generic keys across the cycles.

| Cycle | Expected clear output | Native absolute complex projection error | Hybrid absolute complex projection error |
|---:|---:|---:|---:|
| 1 | $A(x)$ | $6.93\cdot10^{-7}$ | $5.87\cdot10^{-7}$ |
| 2 | $A(A(x))$ | $9.61\cdot10^{-7}$ | $7.71\cdot10^{-7}$ |

Both paths retain level 2 at $2^{31}$ after each projection and meet the same $2\cdot10^{-4}$ tolerance. The second result includes error accumulated from the first. The 32-slot small-ring replay also passes. The independent 128-slot correctness pilot ran in 25.36 seconds including key setup and diagnostics, with 5,420,974,080 bytes peak RSS. Its stage times describe that pilot. [Two-cycle measurements](../../benchmarks/batch-011-asymmetric-refresh-replay.json), [executable replay](../../experiments/ckks/asymmetric_replay_test.go).

## Work, exposure, and next decision

Stock ModUp builds 17 copies of the shared digit and applies $17(17+|P|)$ digit limb NTTs before consuming the 17 or 9 active rows. Preaggregation uses one shared digit and executes one pointwise product per ciphertext component. Preparing the aggregate uses $2(R-1)N(17+|P|)$ modular additions for $R$ rows and retains $2N(17+|P|)$ coefficient words. Appending it to the existing bank adds a deterministic function of the already exposed rows. The counts exclude the lift of the body, shared lowering, and Trace. [Pinned scratch digit pool](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/pool.go#L114-L121).

Each native bank publishes both bridge directions, one relinearization key, and the same 26 Galois key identifiers including the projection key. Native key-set size is 4.49 GB serialized at one-56 and 2.51 GB for each asymmetric profile. The actual grouped return uses independent full-$QP$ row masks and a fresh error per row from the same bounded discrete Gaussian with standard-deviation parameter 3.2 and bound 19.2. Its 14 rows occupy 139,460,608 bytes of raw limb payload. Hybrid exposure includes asymmetric return rows and one-56 generic keys. The bidirectional bridge carries secret-dependent messages in both directions. The joint related-message assumptions, suitability of security estimation for these mixed key distributions, and comparable security levels across profiles remain unresolved. [Lattigo key generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go#L245-L324).

The sampled native two-P stage times serve as failure diagnostics. The hybrid uses the same $Q$ for handoff and restores the same level and scale. It completes a refresh with a grouped return and one-56 generic switching. A fully grouped refresh needs a common grouped decomposition for Trace and rotated/hoisted DFT evaluation, shared lowering in DFT giant steps, and compatible relinearization for the EvalMod polynomial and its double angles. The pinned evaluator uses fixed-width rows in those paths. The next step is a generic grouped Trace with an exact measured integer residual. [Native linear-transform evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans_evaluator.go) · [Native CKKS evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go) · [Independent review](../reviews/batches-010-012.md)

## Reproduction

```sh
cd experiments/ckks
GOMAXPROCS=2 go test -count=1 -run '^TestAsymmetricRefresh(Small|ReplaySmall)$' -v
GOMAXPROCS=2 GOMEMLIMIT=5400MiB \
  MOLLU_ASYMMETRIC_REFRESH_REPORT=../../benchmarks/batch-011-asymmetric-refresh.json \
  go test -count=1 -run '^TestAsymmetricRefreshReference$' -timeout=6m -v
GOMAXPROCS=2 GOMEMLIMIT=5400MiB \
  MOLLU_ASYMMETRIC_REPLAY_REPORT=../../benchmarks/batch-011-asymmetric-refresh-replay.json \
  go test -count=1 -run '^TestAsymmetricRefreshReplayReference$' -timeout=3m -v
```

The full instrumented run used Go 1.25.2 on a macOS Apple M1 Max. It completed in 50.26 seconds at 5,420,384,256 bytes peak RSS. The raw stage times are single-run measurements. Fresh draws change residuals and slot errors.

The lead reran the strict numerical gates and the isolated high-degree
switches on the same host. The full measurement reproduced the precision
classification with fresh randomness at 5,445,255,168 bytes process peak
RSS. Its additional complex RMS and relative metrics use 0.05 as the
minimum expected magnitude for relative error. The isolated switches use
public master seed 2026120210 and three fixture labels based on the exact
auxiliary basis. [Strict full-refresh data](../../benchmarks/batch-011-asymmetric-refresh-strict-m1-max.json) · [Isolated data](../../benchmarks/batch-011-asymmetric-isolated-m1-max.json)

~~~sh
GOMAXPROCS=2 MOLLU_ASYMMETRIC_SWITCH_REPORT=/tmp/mollu-isolated.json \
  go test -p=2 -run '^TestAsymmetricIsolatedSwitch$' -count=1 -v .
~~~
