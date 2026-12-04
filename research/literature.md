# Literature and novelty registry

Reviewed through 2026-12-04. These are primary papers or public implementation sources. ePrint identifiers refer to the linked revisions. Reported performance from those papers is external evidence.

## Construction and compatibility surveys

B245–246 price both eigenspaces of one involution on a prepared
BGV receiver. Geelen's trace decompositions already select
coefficient subrings with Galois maps. B247 uses the standard
CKKS complex embedding to pair real head products at a trusted
readout. Smart and Vercauteren show extension-field SIMD using
cyclotomic factors, the mechanism behind B248's degree-two
modular comparison. The specialization, capacity witnesses and
paid byte totals are workload-specific. [Geelen, §§3.2.1 and 4](https://eprint.iacr.org/2024/153) ·
[CKKS](https://eprint.iacr.org/2016/421) ·
[Smart–Vercauteren SIMD](https://eprint.iacr.org/2011/133) ·
[Decisions](decisions/batches-244-248.md)

B250 distinguishes the first fresh BGV tensor from the dependent
square after rotations and a drop. Marcolla, Murru and Urani give
separate variance analyses for squares and rotated ciphertext
products. Their experimental modulus selection leaves the special
key-switch modulus outside its comparison. Kim, Polyakov and
Zucca price a different scale-invariant exact tensor with its
own auxiliary arithmetic. B252 finds the known Hu et al. storage
schedule attains the exact key-switch frontier on the 64-feature
fold. The contribution is the bounded dependency proof and charged
subset accounting on B249's actual key geometry.
[Dependent BGV phases, §§4 and 6.2](https://arxiv.org/html/2611.30499v1) ·
[BGV and BFV arithmetic](https://eprint.iacr.org/2021/204) ·
[Hu et al., §4.5 Algorithm 3](https://opencryptology.org/2023/1407/versions/20260428T172000Z.pdf#page=19) ·
[Decisions](decisions/batches-250-252.md)

B184's exact torus argument concerns independently translated
linear state over a two-primary ring. The odd split-field
control verifies a separate finite guarded chart. B186 tests
the phase character at the actual low prime and finds that
both exact nominal field interpolations fail immediately at
neighboring phases. SPRU uses complex roots to bypass the
arithmetic carry, and SWIFT evaluates harmonic powers in
parallel. The late-gather calculation in B185 prices canonical
dense CtS. Zheng's repeated-slot work exploits a different
domain and operator layout. [B184](batches/184-periodic-state.md) ·
[B185](batches/185-late-periodic-return.md) ·
[B186](batches/186-prime-character.md) ·
[SPRU](https://eprint.iacr.org/2025/651) ·
[SWIFT](https://opencryptology.org/2026/1163) ·
[Zheng](https://opencryptology.org/2026/1023)

B187 reduces the protected address problem to a bounded
integer quotient and a comparison. The direct precedents for
the missing protected operations include modular reduction
and digit extraction in CKKS and discrete integer carry
arithmetic. Their bootstrapping, error and key costs belong
in the complete comparison before choosing a divider.
[Address correction](batches/187-address-correction.md) ·
[Modular reduction and bit extraction](https://eprint.iacr.org/2024/1638) ·
[Discrete integer carry](https://eprint.iacr.org/2025/066)

B188's finite chart absorbs the omitted comparison. B190
uses invariant integer division by multiplication and a
shift inside a public same-secret phase translation. The
sign-compatible term map is needed when preserving shared
negacyclic masks. Prime-power digit removal supplies a
dyadic interface, while the value circuit needs a canonical
scalar under its split odd-field key. Lee and Yoon's
discretization scheme addresses the precision loss of coarse
torus addresses. A B190 same-secret collision rules out
that coarse address interface on this workload. These are
direct precedents and concrete correspondence conditions.
[B188](batches/188-protected-quotient.md) ·
[B190](batches/190-affine-address.md) ·
[Invariant division](https://doi.org/10.1145/178243.178249) ·
[Prime-power framework](https://eprint.iacr.org/2022/1363) ·
[Torus discretization](https://eprint.iacr.org/2023/402)

B191 uses ordinary RGSW blind rotation for a small
BGV value-field return and exposes fixed rounded-sum
collisions. B192's Taylor path prices derivative
correction at the actual phase and weighted value
boundary. B195 uses the established subtractive dither
law with one offset across the alternatives of each
block and public subtraction before the body round.
The signed mask constraints restrict sharing of
that particular randomized arithmetic. B194 uses
the standard diagonal Padé approximation to exp and
the B020 projective identity. Its obstruction
concerns the conditioning of the actual combined
denominator with the unchanged inverse-root circuit.
[Wide-field return](batches/191-wide-field-bit.md) ·
[Derivative correction](https://eprint.iacr.org/2026/1533) ·
[Block dither](batches/195-block-dither.md) ·
[Dithered quantizers](https://ieeexplore.ieee.org/document/256489/) ·
[Projective Padé](batches/194-projective-pade.md)

B196 uses the randomized modulus-switching argument
discussed after Liu and Wang's Lemma 3.1. Its result
is compatibility with a physical shared mask and
a conditional gain guard on the pinned roster.
B197 audits seeding on the actual CM-GGSW body
layout and compares large cohorts with reused
translated pairs. The interleaving preserves the
coefficient phase and leaves slot conversion open.
B198 uses one approximate signed table on
the saturated antipodes with a third-order correction.
The failed stock budget separates these arithmetic
results from an encrypted deployment. [Randomized modulus switching](https://opencryptology.org/2023/910/versions/20230612T074244Z.pdf#page=8) ·
[Common-mask key rows and seeded costs](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=42) ·
[Derivative correction](https://eprint.iacr.org/2026/1533) ·
[Current decisions](decisions/batches-196-198.md)

B199 tests the truncation grid of the pinned
extended and block-binary blind rotation. The
first and later updates vanish for the direct
low-code table. The matched high-code control
and ordinary mask-seeded price screen delimit
that result. [Extended TFHE](https://eprint.iacr.org/2023/402) ·
[Block-binary blind rotation](https://eprint.iacr.org/2023/958) ·
[B199 evidence](batches/199-low-code-rotation.md)

B200 separates the direct componentwise modulus
switch from the repack-plus-Fmod approach in
PEGASUS. Its centered-capacity argument bounds the
consumer at the carried scale, and its fixed-scale
lift keeps the torus wraps. B201 prices translated
table overlaps before a proposed weighted return.
Multi-value PBS can use other integer-linear
readouts, and the tested one-digit ideal phase lattice
has a distinct precision condition. B202 uses standard
balanced factored evaluation and tests the prior
all-head guard on disjoint actual inputs. Its
head-zero observation motivates a separate
consumer-contract experiment. [PEGASUS §III-D](https://eprint.iacr.org/2020/1606.pdf#page=6) ·
[Multi-value PBS](https://doi.org/10.1007/978-3-030-12612-4_6) ·
[CKKS polynomial depth baseline](https://eprint.iacr.org/2020/1549) ·
[B200–202 decisions](decisions/batches-200-202.md)

B203 retains the standard balanced polynomial evaluation and
changes the accuracy contract to match the actual head-zero
gamma consumer. B205 applies rational Bernstein enclosures to
the same fit and prices the remaining vector operands. In B204
the BFV coefficient scaling and the BGV metadata tag are distinct
from the recentering required by the next product. The alias
concerns the pinned ordinary product and declared torus chart.
[CKKS polynomial scheduling](https://eprint.iacr.org/2020/1549) ·
[BFV in the torus, CHIMERA §3](https://eprint.iacr.org/2018/758) ·
[Lattigo v6.2.0 BGV tensor](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L592-L681) ·
[B203–205 decisions](decisions/batches-203-205.md)

For B208, BootMMPM's companion monomial cycles use the known
polynomial-vector mechanism for wider lookup addressing. Meta-PBS
uses repeated input refinement and coefficient replication to
control address perturbations. B208 asks about the amplitude and
noise of canonical odd-ring output at the first encrypted value
product, with ciphertext assembly still owed. B209 uses the
existing pinned scalar-add kernel with the receiver's input scale
already initialized. [BootMMPM §4](https://opencryptology.org/2025/1717.pdf) ·
[Meta-PBS §§3 and 5](https://opencryptology.org/2025/2284.pdf) ·
[Lattigo scalar addition](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L50-L130) ·
[B207–209 decisions](decisions/batches-207-209.md)

B211 uses exact centered representatives for a low-field BGV
value carrier and the known idea of an extension-field scalar
acting on its feature module. Its twisted basis fixes the
nonwrapping head fold; the encrypted transforms remain a separate
cost. B212 and B213 use the existing projective RMS cancellation
with one learned shared denominator. The finite dual bounds
concern the tested cross-head statistics. THOR's normalization
applies inside attention rows, with different semantics from that
common head denominator. [FIMD](https://eprint.iacr.org/2022/771) ·
[THOR](https://eprint.iacr.org/2024/1881.pdf#page=9) ·
[B210–213 decisions](decisions/batches-210-213.md)

B214 uses the reverse feature-block placement in Cheetah's FC
protocol with two encrypted operands and a BGV degree-two auxiliary
drop. B216 applies the local convolution mechanism from NeuJeans
to query CRT factors, with application-specific integer lifts and a
finite noise frontier. Selective encrypted release remains separate
from a coefficient test. B215 uses common-subexpression elimination
on an identical realized quadratic component and preserves the
pinned native constant codec. These are receiver, implementation
and error findings within known algebraic mechanisms.
[Cheetah §3.1](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf) ·
[NeuJeans §3.2](https://arxiv.org/pdf/2312.04356#page=7) ·
[Lattigo BGV and CKKS](https://github.com/tuneinsight/lattigo/tree/v6.2.0/schemes) ·
[B214–216 decisions](decisions/batches-214-216.md)

B217 keeps the prior coefficient/CRT mechanism and increases the
number of smaller plaintext fields. The new comparison is a finite
capacity and simultaneous-error frontier for the actual packet.
The centered decoder induces a cyclic interval of acceptable
phases. Its width rules out compensating this three-field profile
by alternate lifts that preserve the decoded value coefficients.
This argument applies to the fixed coefficient layout and error
box. [BGV phase convention](https://eprint.iacr.org/2011/277) ·
[NeuJeans local convolution](https://arxiv.org/pdf/2312.04356#page=7) ·
[B217 decision](decisions/batch-217.md)

The B178 residue projection uses a module decomposition before the
standard rounded switch. Its two sign calls use binary-block PBS and
one known negacyclic half-table rule. The fixed chart admits an exact
same-head antipodal conflict and its serial scaling misses the full
attention budget. BatchBoot supplies a packed throughput reference
for independent low-precision messages. An encrypted gain would need
a comparable accuracy and key contract through the next consumer.
[Sample extraction](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=41) ·
[Block binary TFHE](https://eprint.iacr.org/2023/958) ·
[BatchBoot](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao) ·
[B178](batches/178-module-sign-return.md)

The shared P47 schedule applies the Paterson–Stockmeyer decomposition
and lazy CKKS block evaluation to an earlier encrypted value product.
Its scale-tuned explicit power roster is a workload-specific native
schedule. The direct F40 negative result concerns a split-field
gain with a fixed decoded image. High-rank Galois evaluation and
prime-power digit extraction can change the algebraic contract and
fall outside that scalar obstruction. The first encrypted RMS
successor uses the public trained weights and a bounded-range fit at
the same semantic boundary as Prune, with a distinct slot layout.
[Paterson–Stockmeyer](https://doi.org/10.1137/0202007) ·
[Lazy CKKS polynomial evaluation](https://eprint.iacr.org/2020/1549) ·
[Galois BFV evaluation](https://eprint.iacr.org/2023/1304) ·
[BGV/BFV digit extraction](https://eprint.iacr.org/2022/1363) ·
[Polynomial RMS in Transformer analysis](https://arxiv.org/abs/2607.04819)

- [Ciphertext representations, multiplication and AI](literature/ciphertexts-and-ai.md) covers GSW, Mali, Gentry–Lee, Park, Trace-Factored BigSwitch, generalized batched switching, Tricycle and Perseus. It follows the closest matrix-native literature and derives an error interface for direct and trace-factored switching.
- [Bootstrapping and refresh](literature/refresh.md) covers NeuJeans, Fast and Fused, EvalRound+, General Functional Bootstrapping, SHIP, PaCo, GL refresh and Zheng's repeated-slot construction.
- [Precision, scheduling and hardware](literature/precision-and-schedules.md) covers ELASM, DaCapo, Orbit, Focal Units, Halevi–Shoup, ARK, efficient keyset design, triple-hoisted BSGS, Lodia and Osiris. It derives an extension to the level-aware contextual dominance criterion.
- [Evaluation-key security](literature/evaluation-key-security.md) covers related randomness, affine and polynomial KDM, approximate decryption exposure, concrete-parameter guidance and counter-based key regeneration.
- The [compatibility matrix](literature/compatibility.md) records conditions, failed transfers and exact construction overlap. [RNS grouping](constructions/rns-partitions.md) follows the hybrid switching and modulus design in Grafting.

The [Batch 007 RNS review](literature/rns-joint-planning.md) records the direct KLSS and Seo–Min precedents, the stronger transform alternatives and the scoped degree-32768 and degree-65536 screening assumptions.

The [bridge and decomposition review](literature/bridge-and-decomposition.md) traces the pinned sparse encapsulation and related-key transcript, the KLSS stock CPU run, and exact carry requirements for cross-group decomposition. The [Batch 013 review](reviews/batch-013.md) compares automorphic secret supports with ordinary lazy placement and algebraic rewriting. Its shared-error companion applies deterministic affine arithmetic to a repeated CKKS parent. [HEIR](https://heir.dev/docs/design/relinearization_ilp/) · [CKKS precision loss](https://eprint.iacr.org/2022/162) · [Composable CKKS estimates](https://eprint.iacr.org/2024/853)

The projection-to-attention CKKS control uses the established SIMD dot and complex real-pair arithmetic. The centered split weighs fewer gap bits against one extra encrypted rotation. Prime-power digit removal operates in a different plaintext algebra from the odd split field in this comparison. Functional bootstrapping offers a distinct return mechanism and must price the payload, protected input range and conversion into a periodic coefficient image. [Packed matrix operations](https://eprint.iacr.org/2018/1041) · [DuetFHE §II-B](https://arxiv.org/html/2611.29350v1#S2.SS2) · [Prime-power digit extraction](https://eprint.iacr.org/2022/1363) · [Functional bootstrapping](https://eprint.iacr.org/2021/1135) · [Sparse polynomial functional bootstrapping](https://eprint.iacr.org/2024/1376) · [Mollu decision](decisions/batches-154-157.md)

CHIMERA supplies the scheme-switching precedent for a torus phase.
Lee–Yoon extended TFHE supplies the larger scalar accumulator.
Mollu's scalar trial uses the realized coefficient phase and loses
accuracy and time at that boundary. Geelen's exact transforms
cover the related coefficient and slot representation question.
The fused three-way trace is an application-specific ingress
schedule. Test a single protected packed phasor against general
functional CKKS bootstrapping and its Fourier-extension variant.
[CHIMERA](https://doi.org/10.1515/jmc-2019-0026) ·
[Extended TFHE](https://eprint.iacr.org/2023/402) ·
[Exact transforms](https://eprint.iacr.org/2024/153) ·
[Functional CKKS](https://eprint.iacr.org/2024/1623) ·
[Fourier extension](https://eprint.iacr.org/2026/367) ·
[B158–163 decision](decisions/batches-158-163.md)

Splitting the sparse secret over `X^16` and combining error-bearing
rows gives the B166 selection map into `X^4` without changing the
encrypted ring degree. Field Switching's target-linear trace and
HERMES's module packing are relevant algebraic baselines. The
restricted CoeffToSlots literature treats genuinely supported
plaintexts. B166 obtains that support by a paid return. Keep the
fixed-row rank result within its required complete polynomial map.
[Field Switching](https://eprint.iacr.org/2012/240) ·
[HERMES](https://eprint.iacr.org/2023/1244) ·
[PaCo](https://doi.org/10.1007/978-981-95-5122-4_2) ·
[Sparse transforms](https://eprint.iacr.org/2026/1023) ·
[B166](batches/166-projected-return.md)

FPTQuant gives the directly overlapping pre-RoPE query/key and value/output transforms for quantization. The Prune FHE fixture applies the same compatibility question to encrypted arithmetic. Real-slot and mixed-radix work provide representation baselines for future matched experiments. [FPTQuant](https://proceedings.mlr.press/v306/van-breugel26a.html) · [Native CI refresh](https://eprint.iacr.org/2026/2618) · [CI-GL](https://eprint.iacr.org/2026/2887) · [Mixed-radix bootstrapping](https://opencryptology.org/2026/853)

## Scheme baselines

| Reference | Construction or boundary |
| --- | --- |
| Cheon, Kim, Kim, Song, *Homomorphic Encryption for Arithmetic of Approximate Numbers*, ASIACRYPT 2017 | CKKS approximate slot arithmetic, rescaling and RLWE phase semantics. [2016/421](https://eprint.iacr.org/2016/421) |
| Cheon, Han, Kim, Kim, Song, *Bootstrapping for Approximate Homomorphic Encryption*, EUROCRYPT 2018 | Modulus raise, coefficient/slot transforms and approximate modular reduction. [2018/153](https://eprint.iacr.org/2018/153) |
| Kim and Song, *Approximate Homomorphic Encryption over the Conjugate-invariant Ring*, ICISC 2018 | Real-slot arithmetic in a conjugate-invariant ring. [2018/952](https://eprint.iacr.org/2018/952) |
| Fan and Vercauteren, *Somewhat Practical Fully Homomorphic Encryption*, 2012 | BFV scale-and-round exact modular arithmetic. [2012/144](https://eprint.iacr.org/2012/144) |
| Brakerski, Gentry, Vaikuntanathan, *(Leveled) Fully Homomorphic Encryption without Bootstrapping*, ITCS 2012 | BGV exact modular evaluation and leveled modulus management. [2011/277](https://eprint.iacr.org/2011/277) |
| Gentry, Sahai, Waters, *Homomorphic Encryption from Learning with Errors*, CRYPTO 2013 | Approximate-eigenvector gadget representation. Its matrix ciphertexts encode scalar-scale eigenvalue semantics. [2013/340](https://eprint.iacr.org/2013/340) |
| Ducas and Micciancio, *FHEW: Bootstrapping Homomorphic Encryption in Less Than a Second*, EUROCRYPT 2015 | LWE ciphertext with refresh by homomorphic accumulator. [2014/816](https://eprint.iacr.org/2014/816) |
| Chillotti, Gama, Georgieva, Izabachène, *Faster Fully Homomorphic Encryption: Bootstrapping in less than 0.1 Seconds*, ASIACRYPT 2016 | GSW external product, torus and fast gate bootstrapping lineage. [2016/870](https://eprint.iacr.org/2016/870), [TFHE source](https://github.com/tfhe/tfhe) |
| Al Badawi et al., *OpenFHE: Open-Source Fully Homomorphic Encryption Library*, 2022 | Reproducible BFV/BGV/CKKS, FHEW/TFHE-style evaluation and public examples of CKKS↔FHEW switching. Verify each release against the demanded pair of schemes. [2022/915](https://eprint.iacr.org/2022/915), [Switching example](https://github.com/openfheorg/openfhe-development/blob/main/src/pke/examples/scheme-switching.cpp) |

## Refresh, precision and key schedules

- Halevi and Shoup, *Faster Homomorphic Linear Transformations in HElib*, CRYPTO 2018, gives the strongest directly relevant BSGS and hoisting baseline. Bossuat, Mouchet, Troncoso-Pastoriza and Hubaux implement efficient full-RNS CKKS bootstrapping and double hoisting. [2018/244](https://eprint.iacr.org/2018/244), [2020/1203](https://eprint.iacr.org/2020/1203)
- Ju, Park, Kim, Kang, Kim, Cheon and Ahn, *NeuJeans*, CCS 2024, directly anticipates same-granularity StoC fusion in §4.2, support blowup and extensions to fully connected layers. Bae et al., *Plaintext-Ciphertext Matrix Multiplication and FHE Bootstrapping: Fast and Fused*, explicitly fuse matrix multiplication with refresh. Yu et al., *Lodia*, tracks diagonal expansion under adjacent factor fusion. These make the generic FHE-001 mechanism known. [NeuJeans](https://arxiv.org/html/2312.04356#S4.SS2), [2024/1284](https://eprint.iacr.org/2024/1284), [2025/1425](https://eprint.iacr.org/2025/1425)
- Alexandru, Kim and Polyakov, *General Functional Bootstrapping using CKKS*, provides a slot-local nonlinear LUT baseline. Choe, Kim, Stehlé and Suvanto investigate high-precision noniterative discrete CKKS bootstrapping. Zheng's sparse CtS/StC changes the use of repeated slots and the EvalMod domain. Score them against an explicit ciphertext layout and approximation contract. [2024/1623](https://eprint.iacr.org/2024/1623), [2025/1786](https://eprint.iacr.org/2025/1786), [2026/1023](https://eprint.iacr.org/2026/1023)
- Sung, Seo, Kim and Min, *EvalRound+ Bootstrapping and Its Rigorous Analysis for CKKS Scheme*, studies reduced modulus consumption. ELASM optimizes error and scale, DaCapo chooses bootstrap placement, and Orbit uses coupled rescale/bootstrap planning. FHE-003 supplies a restricted formal policy within an established research direction. [2024/1379](https://eprint.iacr.org/2024/1379), [ELASM](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo), [DaCapo](https://www.usenix.org/conference/usenixsecurity24/presentation/cheon), [Orbit](https://www.usenix.org/conference/usenixsecurity26/presentation/zhou)
- Kim et al., *ARK*, MICRO 2022, adjusts and cancels BSGS rotations across DFT stages and chains rotations to reuse keys. Joo, Ha, Oh and Paek optimize key sets and paths. Lattigo's canonical BSGS source and Poulpy's prepared transforms provide executable comparisons. FHE-005 is provisionally a distinct single-layer schedule variation within this family. [ARK §IV-A](https://arxiv.org/html/2205.00922#S4.SS1), [Joo et al.](https://doi.org/10.3390/s25144320), [Lattigo source](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go), [Poulpy](https://github.com/poulpy-fhe/poulpy/blob/main/docs/spec/lt_bsgs.md)

## Matrix and AI workloads

- Jiang, Kim, Lauter and Song, *Secure Outsourced Matrix Computation Based on Homomorphic Encryption*, CCS 2018, is an early packed matrix comparator. Bicyclic encoding and Tricycle give refined workload-dependent CKKS matrix encodings. Park's CC-MM uses coefficient-domain matrix arithmetic and conversion. [2018/1041](https://eprint.iacr.org/2018/1041), [2024/1762](https://eprint.iacr.org/2024/1762), [2025/1200](https://eprint.iacr.org/2025/1200), [2025/448](https://eprint.iacr.org/2025/448)
- Craig Gentry and Yongwoo Lee, *Fully Homomorphic Encryption for Matrix Arithmetic*, CRYPTO 2026, is the matrix-native RLWE baseline. Crockett, Gentry, Hyojun Kim, Yeongmin Lee and Yongwoo Lee show native matrix CtS/StC. Park et al. factor BigSwitch to redesign the key material and amortize trace postprocessing. Mali uses a distinct noncommutative matrix-ring, secret-action and Module-LWE approach. [2025/1935](https://eprint.iacr.org/2025/1935), [2026/956](https://eprint.iacr.org/2026/956), [Trace-Factored BigSwitch](https://opencryptology.org/2026/2058), [2025/972](https://eprint.iacr.org/2025/972)
- DESILO exposes a binary GL API with CPU wheels for macOS ARM64 and Linux x86-64. Its v2.1.0 license describes non-commercial research and redistribution terms. A binary API does not establish reproduction of the paper's FLINT experiment. [Matrix API](https://fhe.desilo.dev/2.1.0/matrix_quickstart/), [Artifacts](https://pypi.org/project/desilofhe/2.1.0/), [License](https://fhe.desilo.dev/2.1.0/license/)
- POLARIS and *Bootstrapping is All You Need* are encrypted encoder-Transformer sources for functional-refresh workloads. Benchmark prefill and autoregressive generation as separate problems with explicit state, precision and output policy. [2026/935](https://eprint.iacr.org/2026/935), [2026/1255](https://eprint.iacr.org/2026/1255)

## Security and hardware

- Li and Micciancio show why approximate decryption exposure needs its own security treatment. The current HE security guidelines provide concrete-profile guidance. Sparse structured Ring-LWE can require a different screen from a generic LWE estimator. [2020/1533](https://eprint.iacr.org/2020/1533), [2024/463](https://eprint.iacr.org/2024/463), [2026/366](https://eprint.iacr.org/2026/366)
- ARK and the Osiris systolic approach analyze key movement, memory and modular arithmetic in specialized hardware. Batch 001 records CPU timings and symbolic work and storage only. [ARK](https://arxiv.org/abs/2205.00922), [Osiris](https://doi.org/10.1145/3788287)

## Batch 014 follow-up

- **Sparse return and generic Trace.** Sparse-secret encapsulation
  supplies the opposing dense/sparse switch boundary. Pinned Lattigo
  gives every active return row the same centered lift, while generic
  automorphisms use different RNS digits. Poulpy also implements a
  width-restricted one-row return in base-2^K and compares a fused
  first CoeffsToSlots option. The Mollu result measures this distinction
  in prepared RNS workers and traces native versus exact wide digits on
  the same ciphertext. KLSS and shared-prefix/auxiliary-selection
  remain grouping prior art. [Sparse encapsulation](https://eprint.iacr.org/2022/024) · [Poulpy](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation) · [Fused CoeffsToSlots](https://eprint.iacr.org/2025/1403) · [Grouping literature](literature/rns-joint-planning.md) · [Controlled Trace](constructions/controlled-trace.md)

## Batch 015 deployment comparison

- Sparse-secret encapsulation supplies the two bridge directions.
  Poulpy already issues a width-restricted one-row return. Mollu's
  compact row here is the deterministic sum of realized fixed-prefix
  rows in its RNS representation. Its folded error law differs from
  individually issued fresh one-row keys.
  [Bossuat et al.](https://eprint.iacr.org/2022/024) ·
  [Poulpy](https://www.poulpy.dev/docs/bootstrapping/#sparse-secret-encapsulation)
- KLSS §4.1 already permits arbitrary unequal digits and changes the
  decomposition arithmetic. Its stock timing and parameter choices
  are outside this comparison. The Batch 015 scope is measured exact
  grouped Trace with a complete same-contract native pipeline and
  honest accounting for a required native key shared by the suffix.
  [KLSS](https://eprint.iacr.org/2023/413) ·
  [Minimal deployment](constructions/minimal-refresh-pipeline.md)
- Level-aware switching makes key coverage depend on actual consumers
  and is a direct baseline for future prefix capping. The minimal
  manifests maintain full native levels in both arms. They identify
  the retained native Trace/suffix overlap and its precise active
  levels for a separate consumer-based intervention.
  [Hwang, Seo and Song](https://eprint.iacr.org/2023/1328) ·
  [Dependency manifest](../experiments/ckks/minimal_pipeline_keys_test.go)

## Batch 016 mixed Trace

KLSS §4.1 already supports arbitrary unequal RNS digits. Seo–Min
§§VII–VIII use a shared full-prefix key bank and choose auxiliary
moduli under a precision objective. ARK uses cross-operation reuse
to reduce the rotation-key working set. Here the consumer closure
already includes a full-prefix native rotation. The mixed
implementation chooses that exact key for the first Trace step and
removes its grouped counterpart from the deployed union. The lab
records the measured storage change and the conditional finite
selection theorem. Novelty beyond this workload-specific result
remains unestablished. The next consumer-prefix intervention must
compare matched capped inventories.
[KLSS](https://eprint.iacr.org/2023/413) ·
[Seo–Min](https://doi.org/10.1109/ACCESS.2025.3610909) ·
[ARK §IV](https://arxiv.org/html/2205.00922#S4) ·
[Level-aware switching](https://eprint.iacr.org/2023/1328) ·
[Mixed Trace](constructions/mixed-trace.md)

## Batches 040–041 terminal integer inference

CryptoNets already uses batched polynomial inference on digit
images. Its network and score semantics differ from the frozen
local quadratic UCI classifier. BGV supplies modular arithmetic
and CKKS supplies approximate scaling. Both paths here use the
same rotate-and-sum structure. Halevi–Shoup gives the direct
packing and transformation precedent. The tested design choice
is to compare exact certified output intervals with a public
integer basis whose narrow total permits a smaller discrete
batching prime. The only smaller-degree encrypted control that
passes uses the same ciphertext basis for both output encodings.
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[BGV](https://eprint.iacr.org/2011/277) ·
[CKKS](https://eprint.iacr.org/2016/421) ·
[Halevi–Shoup](https://eprint.iacr.org/2018/244) ·
[Experimental decision](decisions/batches-040-041.md)

## Batches 042–044 quadratic coefficient paths

Cheetah's convolution encodings give the direct precedent for
rotation-free public linear maps and selected coefficient release.
Kim–Li–Lin–Liu's interval encoding isolates products in two
different coefficient embeddings and uses trace-based cleanup in
an HSS setting. The same-input terminal square here uses an
explicit midpoint-free support, a missing-edge anchor and
unrelinearized evaluation in each of BGV and CKKS. These are
workload-specific distinctions. BGV's precision advantage comes
from centered mask lifting and a joint exact output basis under
the bounded support gate. At equal one-limb width, the sampled
matched path does not show a consistent online gain. The natural
nonterminal comparator is to pay for projection or use an
extension with a base-ring secret, as in matrix-native GL. The
complete result gives no general novelty or security claim.
[Cheetah §§1.1.2 and 3](https://www.usenix.org/system/files/sec22-huang-zhicong.pdf) ·
[Interval encoding §2.2](https://eprint.iacr.org/2026/485) ·
[GL](https://eprint.iacr.org/2025/1935) ·
[Coefficient comparison](decisions/batches-042-044.md)

## Batches 045–046 clean encrypted continuation

Gentry–Lee §§3.3–3.4 give the base-ring trace and reciprocal
product construction. HERMES uses dimension exchange for ring
packing. MOAI §3 gives a column-packed encrypted linear algebra
baseline. These are direct precedents for separating base-secret
dimension from physical layout and for applying direct feature
contractions. Batch 045 checks a clean phase through a second
square and measures direct contraction against both materialized
paths on fresh base-ring rows.
[Gentry–Lee](https://opencryptology.org/2025/1935/versions/20260428T172000Z.pdf) ·
[HERMES](https://eprint.iacr.org/2023/1244) ·
[MOAI](https://opencryptology.org/2025/991/versions/20250607T061600Z.pdf) ·
[Contraction decision](decisions/batch-045.md)

CryptoNets establishes polynomial digit inference and batching
across input columns. Kim and Song give the real-vector CKKS
representation. Batch 046 compares the joint output envelope of
one distinct trained integer graph with a real CI-CKKS control
that passes its sampled release gate. Both paths use established
encryption and switching primitives. The observed latency and
serialized bank differences apply to those measured profiles.
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[CI-CKKS](https://eprint.iacr.org/2018/952) ·
[Two-stage decision](decisions/batch-046.md)

## Batch 047 key-free scalar columns

CryptoNets §3.3 packs same-feature values for multiple inferences
and uses polynomial activations. Lattigo supplies sparse NTT
expansion in its CKKS encoder. Han Xia §3 formalizes trace and
projection over subextensions. Batch 047 compares ordinary
integer and approximate scalar evaluation with those layout
capabilities. It applies the BGV trace to the fully decrypted
phase, retains the original physical secret dimension, and
uses a strictly divisible same-ring control for its ordinary
RLWE exposure argument.
[CryptoNets](https://proceedings.mlr.press/v48/gilad-bachrach16.pdf) ·
[Lattigo sparse transform](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/utils.go) ·
[Trace analysis](https://cic.iacr.org/p/3/2/16/pdf) ·
[Batch 047 decision](decisions/batch-047.md)

## Batch 048 physical degree and transport

The Bossuat et al. modulus ceilings supply the ordinary
ternary screening comparison. Batch 048 retains the exact
ordered Q geometry and the same sample-law description for
the realized standard-ring arms. Its CPU claims use the
native per-limb representation. Grafting already gives
single-word composite NTT when small factors fit together.
The compact transport witness uses bit concatenation
without changing the evaluator's modular basis. A combined
arithmetic word must be compared as a separate algorithm.
[Bossuat et al. Table 5.2](https://cic.iacr.org/p/1/4/26/pdf) ·
[Grafting Appendix A.2.1](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=16) ·
[Batch 048 decision](decisions/batch-048.md)

## Batch 049 complete compact transport

SEAL's serialization example gives the closest byte-representation
precedent. Batch 049 compares exact fixed-width residue packing on
both passing inference paths and charges all four codec steps.
Decoding restores native residues before either evaluator runs.
The contribution is a same-workload deployment measurement and
an exact bit-boundary correspondence check.
[Pinned SEAL example](https://github.com/microsoft/SEAL/blob/61cc4c779e4fac2ef13f8d3daab716298d345e2e/native/examples/7_serialization.cpp) ·
[Batch 049 decision](decisions/batch-049.md)

## Batch 050 pretrained gated feed-forward screening

SPA approximates SiLU by retaining its exact odd term and
evaluating the even part by a polynomial. Batch 050 borrows
that split and tests both shared and channel-specific coefficients.
Its output contract applies after the real checkpoint's down
projection, with every preceding gated FFN operation included.
The measured calibration and held-out fidelity, and the exact
integer release range, belong to the specified fit and grid.
[SPA §§3–5](https://arxiv.org/html/2610.32065v1#S3) ·
[Pinned Stories260K](https://huggingface.co/karpathy/tinyllamas/tree/cbffbc90324256436c13dc6b4592c82c1e716354/stories260K) ·
[Batch 050 decision](decisions/batch-050.md)

## Batches 051–053 gated FFN contractions

Martins, Sturdza and Alonso derive complex-step
differentiation from the imaginary terms in Taylor's
expansion. nGraph-HE2 packs compatible real work into both
components for linear CKKS computation. SPA retains the
exact odd SiLU term and fits its even part. Mollu composes
one fused linear projection, a holomorphic antiderivative
and late imaginary extraction to contract the gated product.
The closest real controls here also share the projection,
and can balance real factors to match the polynomial depth.
The measured difference includes the placement and cap of
conjugation. Literature-level novelty remains provisional.
[Complex-step derivative](https://doi.org/10.1145/838250.838251) ·
[nGraph-HE2 §3.1.2](https://arxiv.org/pdf/1908.04172) ·
[SPA §§3–5](https://arxiv.org/html/2610.32065v1#S3) ·
[Batch 053](decisions/batch-053.md)

Watt describes integer-valued polynomial bases and fixed
divisors. The Batch 051 exact alternative uses the sum of
two consecutive generalized binomial bases to encode the
even polynomial. This preserves its modular monomial support
while the selected integer example fits a smaller centered
interval. The qualification at a smaller CRT lane count
depends on the target prime budget and a passing fit.
[Watt §2.1](https://cs.uwaterloo.ca/~smwatt/pub/reprints/2008-casa-symdecomp.pdf) ·
[Batch 051](decisions/batch-051.md)

## Batches 054–056 matched blocked and exact field alternatives

The degree-eight control uses sparse blocked polynomial
evaluation in the Paterson–Stockmeyer family. Public scalar
terms are added to an unrescaled product already in its DAG.
An exact-leading scale choice keeps the down-map encoding
viable. The stepped arm uses the same scheduling principle
on its odd integral and adds the remaining even term to the
last raw product. The compared implementation moves the
real projection cap and holds the blocked operation counts.
[Paterson–Stockmeyer](https://doi.org/10.1137/0202007) ·
[Matched blocked comparison](decisions/batch-056.md)

Pollard gives the discrete transform over finite fields.
Bornemann treats first and higher coefficient recovery by
circle sampling for analytic functions. Smart–Vercauteren
and HElib provide relevant SIMD and prime-power substrates.
The packed field evaluator composes those ideas for a
fused gated block. The first-coefficient alias and the
physical occupancy limit restrict the tested family.
The prime-square alternative uses exact square-zero
arithmetic and a conditional plaintext-normalization handoff.
[Finite-field transform](https://luca-giuzzi.unibs.it/corsi/Support/papers-cryptography/2004932.pdf) ·
[Bornemann](https://arxiv.org/abs/0910.1841) ·
[Smart–Vercauteren](https://eprint.iacr.org/2011/133) ·
[HElib](https://eprint.iacr.org/2020/1481) ·
[Exact field and range results](decisions/batch-055.md)

## Batches 057–059 large-plaintext headroom and finite pipeline failures

BGV modulus switching preserves scaled messages using a
rounding condition. Kim, Polyakov and Zucca compare the
BGV and BFV encodings, tensoring and modulus-management
costs for finite fields. Lattigo v6.2.0 uses the same scalar
plaintext modulus T and centered decoder for its standard
and scale-invariant tensor paths. Scaling an exact output
with T before centering makes both physical noise and
plaintext width relevant. Batch 057 binds that rule to the
actual backend and gives an exact fresh-support collision.
Batch 058 isolates the first raw tensor failure on actual
encrypted gate vectors, and Batch 059 shows the same sampled
failure at a particular smaller three-field allocation. The
decryption method and multiplication schemes are established.
The findings narrow the project's concrete design space.
[BGV](https://eprint.iacr.org/2011/277) · [Kim, Polyakov and Zucca](https://eprint.iacr.org/2021/204) · [Pinned encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go) · [Pinned evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go) · [Batch 057](decisions/batch-057.md)

Spiral §3.4 uses unequal component moduli at a terminal
boundary. Unequal rounding could improve the output codec
after a passing exact pipeline. It cannot address the raw
tensor failure measured here. Compiler or backend changes
must first supply a correct retained phase.
[Spiral §3.4 and Theorem 3.4](https://eprint.iacr.org/2022/368.pdf) · [Batch 058](decisions/batch-058.md)

## Batches 060–064 rebalanced headroom, real packing and exact carry

The rebalanced three-field BGV profile keeps a fixed one-limb
exit and moves width into the active tensor. Both measured
and exact checks place the remaining obstruction at the
actual fourth-power input. Positive terminal margin remains
a sufficient statement conditional on the exact phase.
Output-aware fitting then trades held-out approximation for
integer capacity. Ordinary BGV modulus switching, centered
rounding and fitting in integer-valued bases precede this work.
[Batch 060](decisions/batch-060.md) · [Batch 062](batches/062-output-aware-int-quartic.md) · [Batch 063](decisions/batch-063.md)

Kim and Song's approximate real-ring scheme supports fuller
real packing. The measured CI comparator uses its two physical
halves for the gate and up projections and aligns them late.
The blocked polynomial schedule shares the Paterson–Stockmeyer
baseline. The tested CI packing improves sampled approximation
and loses whole-request CPU time to the blocked complex arm.
[Kim and Song](https://eprint.iacr.org/2018/952) · [Paterson–Stockmeyer](https://doi.org/10.1137/0202007) · [Batch 061](batches/061-real-ci-timing.md)

Shenoy and Kumaresan use redundancy to resolve CRT ambiguity.
Halevi, Polyakov and Shoup recover the carry in their RNS BFV
conversion. Qu and Xu replace floating point with exact integer
operations by exploiting primes near powers of two. The B064
prototype guards directed reciprocal products and uses an exact
fallback without an extra modulus. Its distinct contribution so
far is a reproduced pinned-backend midpoint discrepancy and
the checked arithmetic boundary for this implementation. Exact
integer base conversion is established prior art.
[Shenoy–Kumaresan](https://digitalcommons.uri.edu/ele_facpubs/710/) · [Halevi–Polyakov–Shoup](https://eprint.iacr.org/2018/117) · [Qu–Xu](https://eprint.iacr.org/2024/417) · [Batch 064](decisions/batch-064.md)

## Batches 065–066 exact local conversion and convolution capacity

Qu and Xu §3 estimates a carry using a common near-power-of-two
denominator. Its stated success probability depends on a
distribution of the rounded sum and permits errors of a unit.
Batch 065 instead bounds the directed shift error for each modulus
and resolves the small remaining interval with a centered lift in
two original limbs. This produces a deterministic carry within
the declared basis. The timed Go implementation loses to the pinned
blocked converter and leaves narrower batching questions open.
[Qu–Xu §3](https://eprint.iacr.org/2024/417.pdf#page=7) · [Batch 065](decisions/batch-065.md)

Cheetah's fully connected layer places dot products at selected
polynomial coefficients. Iron Theorem 4.1 uses the `m n k`
coefficient geometry for batched matrix products. Their
continuations use two-party share protocols. Batch 066 bounds
one noninteractive convolution with shared query shifts and
single-coefficient I/O. The proof only needs distinct nonzero
tap classes and zero cross-query probes. The resulting dimension
is too large for the exact 32-query checkpoint. Tile reuse and
subring-embedded public columns are separate representation questions.
[Cheetah](https://eprint.iacr.org/2022/207.pdf#page=6) · [Iron](https://proceedings.neurips.cc/paper_files/paper/2022/file/64e2449d74f84e5b1a5c96ba7b3d308e-Paper-Conference.pdf#page=5) · [Batch 066](batches/066-single-convolution-ffn.md)

## Batches 067–068 repeated-slot and dual linear coefficient schedules

HELiKs covers input-aligned plaintext matrix products and
rotate-and-sum. nGraph-HE2 uses each CKKS coordinate for two
real values. Batch 067 compares these packing operations with
degree-preserving coefficient contraction whose public columns
include the slot embedding. Compact input uses both parts of a
real-linear map. The exact paired affine matrix has no single
complex-linear factorization through half as many coordinates
on the frozen checkpoint. This is a switched representation and
rounding comparison at one pretrained FFN boundary.
[HELiKs](https://escholarship.org/uc/item/30q2b7x0) · [nGraph-HE2](https://eprint.iacr.org/2019/947.pdf) · [Batch 067](decisions/batch-067.md) · [Batch 068](decisions/batch-068.md)

Batch 069 joins both parts of the real-linear projection
at their product scale and shares the trace. The CKKS
operations and the product/rounding order are established.
The measurement distinguishes their compact single-query
schedule from both diagonal CKKS and the matched coefficient
trace on the same pretrained FFN. It leaves ciphertext
transition cost between layers open.
[Batch 069](decisions/batch-069.md)

## Batches 070–072 paired row folds and ordinary output addressing

HELiKs uses input-aligned products and rotate-and-sum on CKKS slots.
Fhelipe accounts for physical layout conversion. Rotom §6.2 uses
fixed-step BSGS and prearranges matrix slots for layout alignment.
The tested specialization puts successive 32-term windows at
stride 33 on the inherited period-64 payload, then writes each
public W2 output at the anchor in the corresponding residue class.
A rotation sum returns ordinary addresses while preserving the
single full-scale down product. A split-scale scatter on the
stride-32 geometry failed the sampled public accuracy gate. The
measured ordinary-output FFN advantage is workload-specific and
literature priority remains provisional.
[HELiKs §4](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7) · [Fhelipe](https://doi.org/10.1145/3656382) · [Rotom §6.2](https://opencryptology.org/2025/1319/versions/20260428T172000Z.pdf#page=9) · [Batches 070–072](decisions/batches-070-072.md)

## Batches 074–079 composed normalization and terminal coefficient controls

EncryptedLLM evaluates polynomial normalization on pretrained weights.
The pinned Lattigo evaluator needs an affine normalization of the
Chebyshev argument before its polynomial schedule. The first-token
study observes a bounded clear fit and a separate encrypted
normalization failure. The output-residue quotient uses the final
subgroup sum to coalesce placement in the down map. Its stage agrees
with slot-layout and BSGS methods already used in layout compilers.
[EncryptedLLM](https://proceedings.mlr.press/v267/de-castro25a.html) · [Lattigo v6.2.0](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator.go#L33-L58) · [Quotient study](batches/079-output-residue-quotient.md)

Cheetah uses coefficient-addressed products. HELUT and IVE-PEL
construct encrypted embeddings for later operations. Batch 077 tests
an isolated public table with a direct coefficient CKKS control. It
shares the server primitive and wire width with BGV, and the released
coefficients expose the table. Terminal readout leaves a separately
charged conversion for a nonlinear successor.
[Cheetah](https://eprint.iacr.org/2022/207) · [HELUT](https://proceedings.mlr.press/v235/kim24ab.html) · [IVE-PEL §1.4](https://arxiv.org/html/2606.03191v1#S1.SS4) · [Exact terminal comparison](batches/077-terminal-first-layer-table.md)

## Batches 082–086 key banks, normalization and continuation

Full RNS CKKS and the pinned Lattigo gadget product provide the
variable native digit counts used in the two-P test. Both
matched banks miss the full physical accuracy contract. The
commuted schedule uses linearity in the inverse RMS scalar. It
reduces the schedule's depth, and its checked row commutator bounds
the effect of decoupled input and output inverse-root values in
exact slot arithmetic. The measured scale split fails accuracy.
Internal scaling choices retain separate noise and QP obligations.
[Full RNS CKKS](https://eprint.iacr.org/2018/931) · [Lattigo v6.2.0](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_gadget_product.go) · [EncryptedLLM](https://proceedings.mlr.press/v267/de-castro25a.html) · [Batches 082–086](decisions/batches-082-086.md)

The grade-orbit bound concerns a single monomial table query and
keyless base-linear grade projection. GHPS ring switching instead
accounts for key material and the changed secret, so the grade
bound leaves that route open. The fixed pretrained table supplies
the coefficient-orbit witness for the restricted shortcut.
[Gentry–Halevi–Peikert–Smart](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf) · [Batch 084](batches/084-grade-projected-continuation.md)

Performer approximates attention through kernel features, and THOR
studies encrypted iterative softmax and normalization. Batch 086
tests a different cut with two separately hidden tokens and a
fixed public sigmoid matrix over their vocabulary. Truncating
per-head gate SVD misses the all-pair maximum error gate. The
matched complex CKKS product can use the same unary factors.
[Performer](https://arxiv.org/abs/2009.14794) · [THOR](https://eprint.iacr.org/2024/1881) · [Batch 086](batches/086-two-private-token-rank.md)

## Batches 088–093 scale placement and narrow nonlinear switching

EVA and ELASM explain rescale placement and scale choices in native
CKKS. The commuted-layer test joins affine outputs and inverse RMS
at an application-specific scale, and the real projection uses
the established conjugation identity. The demonstrated contribution
is the two-level smaller composed schedule and measured first-layer
tradeoff under the stated contract. Moving query normalization
through the score dot must additionally account for the prefix of
the normalized cache key.
[EVA](https://doi.org/10.1145/3385412.3386023) · [ELASM](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo) · [Projected layer](batches/092-real-projected-commuted.md) · [Cache depth](batches/091-deferred-cache-normalization.md)

Guimarães, Borin and Aranha describe Carpov shared blind rotation
in their multi-value bootstrap and specialize it to a sigmoid.
Batch 089 models those established operations on two coupled
coefficients needed at eight actual attention gaps. The finite
output-observable certificate separates this application from a
single low-degree polynomial on all heads. Both affine outputs
share an index and error source. OpenFHE's pinned round-trip
examples supply a direct backend reference at other precision
contracts. The modeled gains precede the required switches.
[Guimarães, Borin and Aranha](https://antonioguimaraes.org/publications/functional-bootstrap-tfhe/) · [OpenFHE scheme switching](https://github.com/openfheorg/openfhe-development/blob/v1.4.2/src/pke/examples/scheme-switching.cpp) · [Batch 089](batches/089-two-token-logit-lookup.md)

Batch 093 rules out a shorter unkeyed word-linear sketch when
the multi-value correction must support full negacyclic source
secret action. GHPS changes rings through key-dependent material.
HERMES charges MLWE-based packing, and functional key switching
performs a keyed linear map. Those algorithms have a different
interface. The bound prices the sketch alone and leaves the
cost of a keyed return open.
[GHPS](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf) · [HERMES](https://eprint.iacr.org/2023/1244) · [Functional key switching](https://doi.org/10.1515/jmc-2019-0026) · [Batch 093](batches/093-multi-value-mask-compression.md)

## Batches 094–100 direct lookup, comparator and return

Crasson and Méhats return a function and its derivative in one
programmable bootstrap for first-order modulus-switch correction.
PBSmanyLUT places several outputs at fixed offsets by switching
to rotation steps divisible by their stride. Batch 097 uses this
established alignment for the four coefficients of a fixed
local cubic while retaining the original gap. Its smaller-ring
counterpart uses one key bank with four direct rotations. The
pointwise compensated rounding and native measurements concern
the pinned two-token model. The recent multi-value noise study
addresses a separate prime-power design and supplies a related
noise comparison. Batch 094 measures the difference-product
amplification in a rank-one negacyclic backend.
[Taylor correction](https://eprint.iacr.org/2026/1533) · [Stride alignment](https://eprint.iacr.org/2024/323.pdf#page=12) · [Shared output-noise analysis](https://eprint.iacr.org/2026/2332)

CHIMERA and PEGASUS incorporate modular phase recovery into
reverse real conversion. Batch 096 supplies concrete
scale and full-mask degree obstructions for treating that
step as recoding at the chosen level. The approach can still
use paid encrypted partial decryption with a justified carry
range. The direct odd Lattigo comparator uses existing
Paterson–Stockmeyer power and lazy giant schedules.
[CHIMERA](https://doi.org/10.1515/jmc-2019-0026) · [PEGASUS](https://eprint.iacr.org/2020/1606) · [Pinned Lattigo polynomial evaluator](https://github.com/tuneinsight/lattigo/tree/v6.2.0/circuits/common/polynomial) · [New decisions](decisions/batches-094-100.md)

Mean compensation already adjusts the LWE body using the public
rounding residuals and the secret's expected contribution. The
authors combine it with late rounding for unrolled keys. The
pending experiment fixes the backend's existing categorical
zero-or-one secret distribution and compares per-mask block
threshold choice with plain mean compensation under the same
key. Separate sorted bootstrapping work chooses rounding modes
to improve divisibility and prune some external products.
[Mean compensation and late rounding](https://doi.org/10.46586/tches.v2026.i1.82-104) · [Sorted bootstrapping](https://eprint.iacr.org/2025/2214)

## Batches 101–106 categorical thresholds, security, and return

The implemented public cut chooses integer lifts by minimizing
conditional centered error for each realized set of categorical
mask coordinates. The circular least-squares problem supplies
the underlying geometry. The specific TFHE operation keeps
the stock categorical key and adds the known expectation
compensation after each public cut. The held-out comparison
reports phase errors and exact lane budgets with one common
bank per draw.
[Intrinsic circular means](https://doi.org/10.1007/s10463-013-0444-7) · [Categorical TFHE](https://eprint.iacr.org/2023/958) · [Mean compensation](https://doi.org/10.46586/tches.v2026.i1.82-104) · [Exact cut](batches/101-categorical-rounding.md)

Published error-width guidelines describe different distributions
from the measured bank's combined categorical prefix and binary
tail. The independent ordinary-LWE screen separates those laws
and the joint exposure. CHIMERA, PEGASUS and pinned OpenFHE use a
separately paid encrypted phase and modular recovery for a real
return. These experiments price that geometry against the model
and expose a restricted degree obstruction on actual sampled
carries. The tuned CKKS control realizes its previously modeled
power schedule on genuine encrypted inputs.
[HE Security Guidelines](https://cic.iacr.org/p/1/4/26/pdf) · [CHIMERA](https://eprint.iacr.org/2018/758) · [PEGASUS](https://eprint.iacr.org/2020/1606) · [Decisions](decisions/batches-101-106.md)

## Batches 107–110 exact modular continuation

CHIMERA §3.1.2 uses public functional switching after ensuring
that TFHE messages lie at multiples of the target inverse
plaintext modulus. It explicitly accounts for the smaller error
tolerance of exact arithmetic. HERMES prices packing and level
recovery. Okada, Player and Pohmann realize programmable
bootstrapping in a BFV host. The one-field Mollu experiment
starts from the realized *dyadic* lookup and tests the exact
nearest-cell condition for a close odd prime. The larger
field and fixed-scale continuation reveal limits of this route.
Proportional modulus switching, Trace packing, public scale
correction, and CRT exact arithmetic have established precedents.
[CHIMERA §3.1.2](https://doi.org/10.1515/jmc-2019-0026) · [HERMES §5.1](https://eprint.iacr.org/2023/1244.pdf#page=25) · [BFV host experiment](https://eprint.iacr.org/2023/1304) · [Realized bridge](batches/108-torus-residue-bridge.md)

Peikert, Zarchy and Zyskind use plaintext digit decompositions
over an evaluation lattice to support high-precision exact BFV
arithmetic. The August 2026 revision defines multiplication
and key switching in §4, describes dGSW bootstrapping in §5.3,
and gives finite-coordinate representation and dGSW phases in
the appendices. The authors report single-operation integer
costs at their own geometry. Mollu's follow-up studies whether
the actual four cubic outputs allow a narrower digit program
and one reusable ordinary rotation bank with enough margin for
one encrypted product. Boneh and Kim give a separate large
integer baseline via nested RNS. The measured three-field
suffix uses ordinary BGV and shared compatible key objects.
[dBFV and dGSW, 2026-08-14 revision](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf) · [Nested RNS](https://eprint.iacr.org/2025/346) · [Measured suffix](batches/109-modular-value.md) · [Batch decisions](decisions/batches-107-110.md)

## Batches 111–117 guarded digit products and paired coefficients

Peikert, Zarchy and Zyskind's §4.4 bounds multiplication
using the lifted phases. Our actual lookup operands show
why a correct terminal digit decode gives little evidence
for an ordinary bilinear product. The asymmetric experiments
specialize the known dGSW external product to prepared small
balanced digits in the same lattice coordinates. The paired
layout gives different model coefficients consistent even and
odd roles across the digit planes, then uses a monomial and
an even successor to select the wanted action. Shared-torus
multi-output lookup and leveled external products predate
this composition. [dBFV and dGSW, August 2026](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf#page=26) · [Aligned multi-output lookup](https://eprint.iacr.org/2024/323.pdf#page=12) · [Matched paired run](batches/115-paired-horner-step.md)

Circuit bootstrapping prepares a ring gadget ciphertext from
an encrypted LWE operand. Classical functional key switching
and the newer multi-value methods are the direct controls
for a server-side producer of the measured prepared powers.
TUTTI is a later parallel small-message CKKS refresh reference
with different representation and output contracts. It gives
no measured comparison against the current packed attention
cut. [Circuit bootstrapping](https://eprint.iacr.org/2017/430) · [Faster and Smaller](https://eprint.iacr.org/2024/323) · [TUTTI](https://arxiv.org/abs/2611.12854) · [Guarded prepared cubic](batches/117-even-guarded-cubic.md)

## Batches 118–122 gap conversion and linear extraction

The pinned FFT-style circuit bootstrapping already combines
multi-output functional bootstrapping, normalization before
HomTrace and gadget multiplication by encrypted ring
secrets. Wang et al. extend the circuit bootstrap to higher
precision integers. Liu, Micciancio and Polyakov, and Ma et
al., treat full-domain flooring and digit extraction.
Li, Liu and Ma's head-first approximate block decomposition
already uses coarse leading information and noncanonical
remainders. Mollu tests the concrete paired consumer with a
reused coarse lookup, redundant pair and correlated error.
The measured native replacements fail the declared useful
consumer. [Integer FFT circuit bootstrapping](https://eprint.iacr.org/2024/1318) · [Head-first decomposition](https://eprint.iacr.org/2024/1672) · [Homomorphic floor](https://eprint.iacr.org/2021/1337) · [FDFB and digits](https://eprint.iacr.org/2023/645)

Extended accumulators can reduce address discretization
error without changing ring-key degree. That addresses a
different error than the post-rotation Trace measured here.
General ring switching already supplies degree-raising
embeddings, and HERMES gives costs for changing layouts.
The same-ring extraction result follows from geometric
orthogonality for a 2-adic negacyclic root. The stride
screen evaluates inherited arithmetic error after changing
that output contract. [Extended accumulators](https://eprint.iacr.org/2023/402) · [HERMES](https://eprint.iacr.org/2023/1244) · [Current results](decisions/batches-118-122.md)

## Batches 123–127 coefficient fields and prepared products

CHIMERA is a direct antecedent for torus-to-ring scale and
representation changes. HERMES prices a degree-raising ring
embedding and related packing interfaces. The shared lookup
uses ordinary CRT scaling atop that kind of degree raise.
Full-domain functional bootstrapping and digit decomposition
already address high-precision input encodings. The batches
compare where the digit and residue representations run out
of phase margin on the same learned table and distinguish
native invariant multiplication from prepared RGSW action.
The single-rational-phase theorem models exact scalar reads
and limits their error multipliers. The full eight-head
experiment shows why that local mechanism needs a separate
folding budget, even when each head decodes correctly.
[CHIMERA](https://eprint.iacr.org/2018/758) · [HERMES](https://eprint.iacr.org/2023/1244) · [FDFB and digits](https://eprint.iacr.org/2023/645) · [Results](decisions/batches-123-127.md)

## Batches 128–129 value width

CryptoNets uses fixed precision with public scaling for the
integer plaintext arithmetic. Legiest et al. evaluate narrower
integer networks through quantization-aware training in BFV.
Mollu's rounded value weights use fixed-point arithmetic at
the prepared right operand of a particular learned table
contraction. The trained parameters stay fixed. The independent
address hull is checked over the complete finite two-token
model domain. The result concerns the required centered CRT
output range. Physical encrypted cost remains a separate
experimental property.
[CryptoNets (ICML 2016)](https://proceedings.mlr.press/v48/gilad-bachrach16.html) · [Neural Network Quantisation for Faster Homomorphic Encryption](https://eprint.iacr.org/2023/503) · [Current decisions](decisions/batches-128-129.md)

## Batches 130–133 projected switching

HERMES's twisted extraction and MLWE packing provide the
underlying decomposition and shared lowering. The projected
switch interleaves two specific source grades for the learned
value contraction. Batched decomposition key switching
also gathers multiple products under the same target before
lowering. GHPS field switching uses a subring secret and a
trace-based field map. B131 keeps a dense large-ring target
secret and transforms its public mask subring at smaller
degree. The branch carries newly added switch noise. The
32-lane CKKS baseline records the terminal price a new
implementation must beat at full occupancy.
[HERMES Eq. 2 and 5](https://opencryptology.org/2023/1244/versions/20260428T172000Z.pdf#page=18) · [Batched decomposition key switching](https://eprint.iacr.org/2026/1340) · [GHPS field switching](https://sites.cc.gatech.edu/fac/cpeikert/pubs/ring-switching.pdf) · [Results](decisions/batches-130-133.md)

## Batches 134–137 packed arithmetic

Cheon and Lee focus precision at selected embeddings.
Their §4.1 average-gain bound precludes a uniform scale
saving from assigning the same focus gain to all occupied
B132 slots. GCKKS reduces precision-modulus cost by using
fewer slots and a public correction per product. In the
§4 `k=8` shape, preserving the B132 pointwise packing at
degree 32,768 would require two 16-query packets. The
paper's high-precision single-square timings do not price
those packets. Mult2 §4 decomposes a value into several
pieces and drops a bounded low-by-low product. Its two
relinearizations, enlarged working basis and periodic
decomposition require pricing at the approximately 34-bit
scale of this already short CKKS cut. None of these
asymptotic high-precision gains is an application timing
result at the B132 packing.
[Focused encoding §4.1](https://arxiv.org/html/2611.32157v1#S4.SS1) · [GCKKS §§4–5](https://opencryptology.org/2026/2524/versions/20261111T181555Z.pdf#page=24) · [Mult2 §§4 and 6](https://eprint.iacr.org/2023/1788.pdf)

Vectorized Batch PIR §III uses client-issued one-hot
factors and successive SIMD contractions. Li–Yamana §4
packs word-wise BFV lookup tables and uses assisted
selection and factors. Cheon–Choe–Park §III-B uses
factored tables and a server-side lookup reduction from a
compact encrypted input. These precede the B136 nibble
construction. Its cubic and feature grade reuse supplies
an application mapping, with a distinct exact centered
field failure measured in the projected fold. The public
diagonal map uses native Halevi–Shoup BSGS.
[Vectorized Batch PIR §III](https://eprint.iacr.org/2022/1262.pdf#page=4) · [Li–Yamana §4](https://globals.ieice.org/en_transactions/fundamentals/10.1587/transfun.2023EAP1114/_f) · [Cheon–Choe–Park §III-B](https://eprint.iacr.org/2024/087.pdf#page=8) · [Halevi–Shoup](https://www.shoup.net/papers/matmul.pdf)

Kim and Song's conjugate-invariant ring supplies the real
CKKS comparator. DuetFHE §II-B and earlier real-channel
packing precede using the real and imaginary components
for independent data. In B137 both features multiply by
the same intended-real gate. One ordinary product suffices
in this case. The trade is a paired terminal representation
and an unresolved price for a different nonlinear successor.
[Kim–Song](https://eprint.iacr.org/2018/952) · [DuetFHE §II-B](https://arxiv.org/html/2611.29350v1#S2.SS2) · [Batches 134–137](decisions/batches-134-137.md)

## Batches 139–147 · Affine bins and public-scale selection

Halevi–Shoup give masked packed rotations and sums in
HElib, and §§4.5 and 6.3 of their later paper give the
minimal-key iterative-baby and giant Horner strategy.
The B143 construction instantiates these on the F25
terminal projection with a degree-eight signed mask and
chosen per-level switching margins. Geelen uses
subring structure in a power-of-two slot-to-coefficient
decomposition. B140 uses the application layout to put
its public head mask in such a subring. The reported
mask failures and the guarded pass are native evidence.
[Algorithms in HElib](https://eprint.iacr.org/2014/106) ·
[Halevi–Shoup rotation strategy](https://www.shoup.net/papers/matmul.pdf#page=11) ·
[Geelen](https://eprint.iacr.org/2024/153) ·
[Native decision trail](decisions/batches-139-143.md)

Integer activation lookup and word-wise private table
evaluation precede B144. B144 evaluates whether a smaller
affine stencil inside each nominal half-bin passes the
full finite projected grid, while modeling the ciphertext
layout needed for two issued weights. Its evidence covers
finite model fidelity and centered width.
[Encrypted integer activations](https://eprint.iacr.org/2023/257.pdf#page=5) ·
[Word-wise tables](https://globals.ieice.org/en_transactions/fundamentals/10.1587/transfun.2023EAP1114/_f) ·
[Affine grid](batches/144-bin-local-affine-grid.md)

B145 realizes the scoped affine layout natively with
scaled exact BGV arithmetic. CryptoNets already uses
fixed-point integer scaling for encrypted inference.
B147 tests whether assigning different fixed-point scales
to the two local coefficients removes the private rounded
product. That fixed profile misses the original accuracy
contract. This outcome concerns the selected precision.
[CryptoNets, §3.2](https://proceedings.mlr.press/v48/gilad-bachrach16.html) ·
[B145](batches/145-encrypted-affine-cut.md) ·
[B147](batches/147-round-free-affine-ingress.md)

Cheon, Choe and Park's public table evaluator uses
homomorphic comparisons and a baby-step/giant-step
factorization. Chung, Kim, Kim and Lee instead encode the
query in a higher-dimensional code before multivariate
interpolation. Cheon, Jang, Kang and Rhee relax the
one-hot requirement entirely by changing the query
evaluation basis and precomputing the table's change of
basis. B146's exact univariate obstruction has premises
that exclude nonlinear query coordinates and refer to
the selector, leaving these distinctions material.
[Tree-based lookup, §§II–III](https://eprint.iacr.org/2024/087.pdf#page=7) ·
[Multivariate LUTs](https://eprint.iacr.org/2024/274) ·
[Independent-vector evaluation, v3](https://arxiv.org/html/2606.03191v3) ·
[B146](batches/146-raw-selector-depth.md)

## Batches 148–151 · Blocked layout and head trace pairing

Halevi–Shoup's Eqs. 21–22 select between two
automorphisms with a public mask for a nonnative
dimension. B148 implements the corresponding composed
rotations and fails at the first giant step. B149 moves
the completed periodic coefficient image with a single
dense layer. The weighted computation then passes, with
three sampled terminal failures after the issuer fix.
[Bad dimensions](https://shoup.net/papers/helib-design.pdf#page=15) ·
[B148](batches/148-head-major-affine.md) · [B149](batches/149-sheared-affine.md)

Gentry–Halevi–Peikert–Smart use field traces and dual
bases in ring switching. Laurent polynomial transforms
also pair positive and negative powers with a trace.
Gentry–Lee §3.3 pairs traces across a separate cyclotomic
coordinate for matrix products. B150 uses the existing
monomial `X`, its actual order-four slot action and
prepared inverse weights. It removes the dense transport
in the same ring and retains native keyed rotations.
The experimental contribution is its phase and workload
trade-off. The trace identity itself is established.
[GHPS §2.1.3–2.1.4](https://eprint.iacr.org/2012/240.pdf#page=9) ·
[Laurent transforms §3.3](https://eprint.iacr.org/2025/957.pdf#page=17) ·
[Gentry–Lee §3.3](https://opencryptology.org/2025/1935/versions/20260428T172000Z.pdf) ·
[B150](batches/150-character-affine.md)

There is also an established composite cyclotomic layout
with the desired native head and grade axes. At index
40,960, the factors of 8,192 and 5 give independent column,
head and row rotations. HElib already supports this
class of BGV rings. An exact CRT-slot check can place the
same logical cut at a different splitting prime. A native
comparison would need a separate CPU backend, split
bases, joint security study and conversion budget.
Defer that branch while the same-ring character path
retains working encrypted precision.
[HElib v2.3.0 native rotations](https://github.com/homenc/HElib/blob/v2.3.0/src/EncryptedArray.cpp#L60-L109) ·
[Mixed-radix cyclotomics §2.3](https://opencryptology.org/2026/853/versions/20261114T033531Z.pdf#page=8)

## Batches 172–177 · Actual continuation costs

B172 and B175 retain the established sparse encapsulation and
CosDiscrete basis. Their results are the tested
input-scale correspondence, key price, and negative results for
two frozen configurations at one encrypted application boundary.
B173 uses established Frobenius-trace pairing and a proposed
prime-power digit deletion. The obstruction applies to its defined
scalar operation before plaintext division. Alternative encrypted
coordinates remain open. In a negacyclic phase, the coefficient at
index j pairs mask coefficient a_i with the antiperiodic secret
coefficient s_(j−i). Sharing the Mask, Appendix B.3 and Algorithm 13,
already exploit that identification for sample extraction and
specify an extra switch when the successor demands the original
key representation. A Mollu continuation must account for that
return and the actual joint law of the signed shifts of one sparse
secret. BatchBoot supplies a distinct batched comparison.
[Sparse encapsulation](https://eprint.iacr.org/2022/024) ·
[CosDiscrete](https://eprint.iacr.org/2019/688) ·
[Galois polynomial evaluation](https://eprint.iacr.org/2023/1304) ·
[Common-mask sample extraction](https://opencryptology.org/2025/2112/versions/20260428T172000Z.pdf#page=41) ·
[BatchBoot](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao) ·
[Exact profile comparisons](decisions/batches-172-177.md)

B174 and B177 use known SIMD diagonal transforms, complex plane
splitting, and rescale placement. B176 isolates a precision
effect of that placement with the same realized keys and
ciphertexts. B177 pays for the higher key caps through a complete
trained first-block cut. Prune's existing CSE and Lattigo hoisting
remain the relevant controls for potential joint affine fan-out.
[SIMD diagonal transforms](https://eprint.iacr.org/2018/1041) ·
[Continuation and cross-project controls](handoffs/attention-successor.md)

## Batches 218–222 · Shared extraction and centered error repair

Carpov, Izabachène and Mollimard factor multiple lookups
through shared blind rotation. Chartier, Koskas and Lemou §2
and Proposition 2 compare shared and single-value output
noise through the same covariance. B218's signed translations
and filter prices specialize this pattern to a guarded
small-field attention chart. B220 supplies a separate
exact-modular requirement. A weighted BGV residue may change
without any centered decoder wrap if the pre-lowering lookup
error is not aligned to the plaintext field. The prepared
B221 receiver requires the canonical phase before its native
weighted tensor. The existing functional lookup technique
does not supply that phase by itself.
[Multi-value bootstrapping](https://doi.org/10.1007/978-3-030-12612-4_6) ·
[Rotate Once, Read Many Times](https://opencryptology.org/2026/2332) ·
[B218](batches/218-shared-field-readouts.md) · [B220](batches/220-protected-carrier.md)

Chartier and Lemou §§4–5 align regular torus messages with a
rounding lattice, isolate small errors, and lift them with a
programmable or comb-packed rotation. B222 instead has an
existing odd P limb with a vanished signal. It asks only for
the small centering carry modulo the destination fields.
Its scope includes exact same-field collisions and a scalar
interpolation degree. Li et al. use BFV homomorphic digit
extraction for packed leveled functional bootstrapping. That
is a control for any alternative packed synthesis of the
low-six-bit correction. The return basis, scaling and key
conversion remain explicit work. Zheng, Li and Wang supply
a separate packed BFV functional bootstrap control for the
entire nonlinear step, with reported costs on their own
parameters and hardware.
[Exact Error Bootstrapping](https://opencryptology.org/2026/2630.pdf) ·
[Leveled Functional Bootstrapping, §6](https://eprint.iacr.org/2025/022.pdf) ·
[Packing-based BFV functional bootstrapping](https://opencryptology.org/2026/975) ·
[B222](batches/222-carrier-carry.md)

## Batches 223–228 · Signed carry and receiver projection

The direct signed lookup uses established antiperiodic
programmable rotation. B224's exact placement result covers
the tested scalar chart, guarded addresses and affine side
inputs. B225 changes where the carry is applied across a
centered auxiliary division. The relevant phase equations are
conditional on the original component remainders. The native
scale-invariant tensor in B226 uses the stock BFV-style rule.
It improves the remainder one stage earlier and still loses
the weighted residue at q. B228 uses the linearity of the
normalized Galois Trace to project both gain and correction once.
The native comparison tests realized switching error separately
and supports a receiver schedule for one protected head.
[Exact Error Bootstrapping](https://opencryptology.org/2026/2630.pdf) ·
[BFV](https://eprint.iacr.org/2012/144) ·
[Pinned Lattigo ring trace](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go) ·
[Decisions](decisions/batches-223-228.md)

B229 isolates two distinct uses of CRT. Li et al. §4.3 and
Algorithm 5 work at fixed degree with lane-specific composite
moduli, per-lane digit decomposition and a split before lowering.
B229 expands the degree at fixed prime bases and tries to reuse
the exact same key coefficients across independently rotated
lanes. Both fixed-prime products are valid. The small-ring
counterexample shows that the cross-prime lift and lowering
of the tested implementation fail to preserve those lanes.
A separate coefficient interleaving does preserve the
realized errors and retains all coefficient work. Sparse
extraction and support-aware CMux in BatchBoot §4.2 make a
different intervention before independent addresses are formed.
[Composite NTT, §4.3](https://doi.org/10.46586/tches.v2024.i1.563-591) ·
[BatchBoot, §4.2](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf) ·
[B229](batches/229-packed-selector.md)

## Batches 230–232 · Exclusive selector blocks and fixed-pitch tables

Lee, Min, Seo and Song fuse a block of exclusive selectors
by premixing shifted rows before one external product.
B230 factors the raw contraction into physical qPR strands
and applies the signed module shifts before one centered
lowering. The block identity is established prior art.
The local result supplies the realized-error difference,
allocation geometry and a guard test for the existing carrier.
[Block-binary Algorithm 2](https://eprint.iacr.org/2023/958.pdf#page=11) ·
[B230](batches/230-block-selector-fusion.md)

LUTune folds a lookup using the permissible outputs under
approximate input rounding. B231 keeps the original rounded
inputs and exactly preserves two output codes on one finite
input domain. B232 rejects the same degree schedule on the
larger vocabulary domain. Descent-PBS changes the accumulator
by a functional key switch and refines in the smaller ring.
Its wide first stage, key material and return remain separate
costs for the exact conflicting head.
[LUTune, §3.2](https://opencryptology.org/2026/3037) ·
[Descent-PBS, §§3–4](https://opencryptology.org/2026/2616) ·
[B232](batches/232-full-head-holdout.md)

## Batches 234–241 · Protected weighted return and a complete keyless classifier

The protected donor reuses the B233 qPR selector update and
combines it with the B228 normalized constant extraction. A
different signed carry is observed for each donor order. Both
give the intended weighted residues under the single checked
head and shared receiver bank. BatchBoot's algorithm starts
from antiperiodic module extraction and encrypted support gaps.
B235 checks that exact extraction on B166 and prices a direct
independent-row implementation before a B221 odd-field return.
The scoped key and arithmetic rejection leaves other protected
selection algorithms open.
[BatchBoot §4.2 and Appendix C](https://www.usenix.org/system/files/conference/usenixsecurity26/sec26_prepub_li-zhihao.pdf) ·
[B234](batches/234-weighted-block-donor.md) · [B235](batches/235-sparse-batch-ingress.md)

Brakerski, Gentry and Vaikuntanathan use modulus switching to
control noise in leveled FHE. In the B240 classifier the first
drop changes the error presented to the second trained square.
B241 measures the combination with a narrow request chain and a
terminal same-key module reply. These are established operations.
The work assigns concrete full-transaction costs to the output
contract, including the wider late-drop wrap counterexample.
HERMES supplies a related module decomposition, with independent
encrypted computation and a different key and return contract.
The conjugate-invariant CKKS packing control uses a real
subring and a direct disjoint-coset projection. Its first native
qualification and subsequent extrema failure constrain the
sampled profile.
[Leveled BGV, modulus switching](https://eprint.iacr.org/2011/277.pdf) ·
[HERMES, module geometry](https://opencryptology.org/2023/1244) ·
[Conjugate-invariant CKKS](https://eprint.iacr.org/2018/952) ·
[Decisions](decisions/batches-234-241.md)

## Batches 262–266 · Compact prepared residual and energy

nGraph-HE2 uses both complex channels for efficient neural network
inference. DuetFHE Equation 2 multiplies the imaginary numerator by
the public cyclotomic phase `X^(N/4)` before one product to compute
both lane squares. B264 implements this prior-art control using two
ready real states and the equivalent monomial `X^(3N/4)`. B265's
stronger control instead uses the original `X^(N/4)` on the imaginary
numerator, shares the head fold, and aligns scales by one bit. The
measured contraction uses two paired-head shards and fewer high-level
operations. DuetFHE's lane-aware polynomial and refresh schedule is
a relevant control for the encrypted successor.
[nGraph-HE2](https://arxiv.org/abs/1908.04172) ·
[DuetFHE §III-A–B](https://arxiv.org/html/2611.29350v2#S3.SS1) ·
[B265 CPU campaign](batches/265-paired-transport.md)

Lee, Hanrot and Jeon give a delayed cyclic-algebra BSGS matrix-vector
algorithm directly in CKKS slots, with a rectangular extension.
Use this as a strong baseline for a future full encrypted decode
projection. B265 starts from already prepared head factors. B266's
ordinary BGV paired-row result concerns a tested fixed-point family.
Decomposed BFV reduces wide-message noise growth with a multi-piece
representation, so the B266 canonical late-drop counterexample
does not cover it.
[Lee–Hanrot–Jeon, Algorithm 5 and Appendix A.2](https://opencryptology.org/2026/3066) ·
[High-precision dBFV](https://web.eecs.umich.edu/~cpeikert/pubs/bfv-hp.pdf) ·
[B266 exact comparison](batches/266-bgv-row-pair.md)

## Batches 267–275 · Sparse coefficient intake and functional normalization

Original CKKS bootstrapping restores a low basis ciphertext
through modulus raising, coefficient extraction and periodic
reduction. Han and Ki's discrete cosine construction approximates
the periodic function near the actual integer sectors. B268
binds this established family to the executed coefficient arrays
and B273 round-trips its actual public DFT diagonals. The audited
failure is specific to the priced full-period transform. The
published ternary modulus guide is used only as an ordinary
parameter screen. [CKKS bootstrapping](https://eprint.iacr.org/2018/153) ·
[Han–Ki](https://eprint.iacr.org/2019/688) ·
[Published ternary guide, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12) ·
[B273 public diagnosis](batches/273-public-cts-diagonals.md)

Alexandru, Kim and Polyakov already use coefficient input and
periodic functional approximation. EvalRound+ and PaCo offer
other representation and precision decompositions. B269 uses
an exact mean-coordinate collision to reject a direct replacement
on the original B265 slot representation. Its supported change
moves the public chart transform into the prepared producer,
with an actual paid extra rescale in B271. B272's single RMS
composition concerns the exact stock sine and B269 chart. A
functional-bootstrapping algorithm or a general depth advantage
is outside the result. Both coefficient-first controls can omit
high StC. The strength of the comparison still depends on a
qualifying tuned separate inverse and on costed compatible
native carry and complex-coordinate stages. [Functional CKKS, §3.1](https://eprint.iacr.org/2024/1623) ·
[EvalRound+](https://eprint.iacr.org/2024/1379) · [PaCo](https://eprint.iacr.org/2025/886) ·
[B269 layout and obstruction](batches/269-periodic-rms.md) ·
[B271 intake](batches/271-paid-scale-rms.md) · [B272 enclosure](batches/272-fused-inverse.md)

## Batches 279–283 · Energy modulus, protected lookup and scalar scale guards

PEGASUS uses sample extraction and homomorphic repacking. FDFB
describes the half-domain restriction that motivated the direct
phase-address control. B280 uses those established ideas to
test an exact nearest-even address with a single common affine
encrypted correction on the pinned RMS target. Its incompatible
slopes are scoped to the frozen full chart and ideal full-phase
address. An actual componentwise address, a smaller secret and
a paid protected return require further analysis.
[PEGASUS](https://eprint.iacr.org/2020/1606) · [FDFB](https://eprint.iacr.org/2021/1135) ·
[B280 direct address](constructions/coefficient-address-rms.md)

B279 and B281 adapt ordinary CKKS rescaling and stock sparse
coefficient transforms by placing the energy and CtS primes
separately from the scalar consumption limbs. The smaller base
fails both charts even under the ideal fold. The wider base
passes the tested prepared producer gate and forms nonzero
transform plaintexts. The comparison does not measure encrypted
functional refresh or establish an algorithmic speed or cost
advantage. [Pinned stock CtS](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L167-L198) ·
[Reduced energy counterexample](batches/279-reduced-energy.md) ·
[Wider energy result](batches/281-wide-energy.md)

ELASM chooses scale schedules jointly with CKKS precision and
execution costs. B282 evaluates one explicit stock schedule
on fresh and zero-mask inputs, with a matching clear polynomial
evaluation. B283 derives a necessary middle-prime width from two
actual Paterson–Stockmeyer baby-step conditions, the fixed
output-scale limit and distinct splitting primes. The certificate
excludes a bounded parameter search for this evaluator. Wider
scale scheduling, alternative evaluators and optimization of a
complete functional refresh remain separate questions.
[ELASM](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo) ·
[Native scalar rejection](batches/282-fresh-scalar.md) ·
[Strict scale certificate](batches/283-scale-budget.md)

## Batches 284–287 · Feasible guard, inadequate scalar accuracy

B284 varies the stock CtS endpoint to keep the ideal public
encoding resolution at greater F. Its exact width bound is
specific to the realized Paterson–Stockmeyer guards and the
declared final scale budget. B285 distinguishes actual DFT
encoding and native Chebyshev powers from the accuracy of the
cosine evaluation. B286 reproduces the zero-mask degree-64
subring through the native cosine and attributes the separate
fixed-point coefficient and giant-lowering errors. Joint choice of coefficients with a fixed
finite-precision format already has classical lattice-based
approaches. B287 adds a conditional width bound for the
physical scale at one rescale boundary in the pinned
evaluator. A separate algorithmic claim needs evidence
about the new arithmetic schedule and its cost.
[Pinned scalar multiplication and rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/scaling.go#L10-L43) ·
[Finite-precision polynomial approximation](https://arxiv.org/abs/cs/0307009) ·
[B284–287 decisions](decisions/batches-284-285.md)

## Batches 288–290 · Additive splits and products of factors

Chen, Chillotti and Song establish the Chebyshev variant of
Paterson–Stockmeyer evaluation. Lee and coauthors combine
lazy relinearization and rescaling with polynomial
approximation for modular reduction. B288 compares a bounded
set of different split points. B289 shares the native power
basis across two real factors, and B290 measures its remaining
rounding structure in a transparent model. The local profile
comparisons leave any new polynomial evaluator and
deployment benefit open.
[Chen–Chillotti–Song, §4.3](https://eprint.iacr.org/2018/1043.pdf#page=14) ·
[Lee et al., lazy BSGS](https://opencryptology.org/2020/1549) ·
[B288–290 decisions](decisions/batches-288-290.md)

B291 uses a separately priced high auxiliary prime to fit
the factored cosine inside the same total width model.
Its directed transparent comparison shows that the selected
power recurrence alone loses sufficient precision. The
parameter intervention supplies neither a new switching
construction nor a security-normalized comparison.
[Compact-basis result](batches/291-compact-factor.md)

B292 distinguishes another exact integer division from a
native centered prime drop. Its count concerns all possible
scalar lifts of a single modular residue. The cost of a
ciphertext-aware construction and its restricted phase
domains remain open. The component witness builds on
the earlier distinction between representatives and actual
phase. [B262 mask rounding](reviews/batch-262-independent.md) ·
[B292 complete-domain result](batches/292-repeated-drop.md)

## Batches 293–294 · Feedback residuals and factor scales

The power feedback is a first-order perturbation identity.
Its efficacy on the archived input assumes exact residual
phases. The auxiliary-lowering witnesses use the distinction
between a centered coefficient lift and the representative
of its decrypted phase. The fixed-denominator power retains
the undivided signal at a larger scale. Several nonzero
factor literals then round to zero in the original schedule.
No additional switching method is established.
[B293 exact ring checks](reviews/batch-293-independent.md) ·
[B294 factor replay](batches/294-fixed-denominator.md)

De Dinechin and Lauter fit polynomials under constraints
imposed by finite-precision evaluation, including omitted
monomials. Min, Lee and Song give composite approximations
for CKKS modular reduction with alternatives to separately
evaluated double angles and arcsine. A next same-cost fit
must preserve enough information to distinguish the B295
chart pair. Its exact T2 collision rules out solving that
case by fitting another deterministic polynomial of the
same single stored word. Keep the incumbent for comparisons
with an additional input feature.
[Incomplete-basis minimax](https://arxiv.org/abs/0803.0439) ·
[Generalized polynomial composites, §3](https://eprint.iacr.org/2025/429.pdf#page=6) ·
[B295 power collision](batches/295-power-collision.md)

B296 derives necessary bypass signs from the established
monotone Chebyshev branches. B297 uses the same finite
dual certificate principle as B089, here on necessary
cosine intervals of a composite decoder. The obstruction
applies to the fixed application chart and degree limits.
[B296 branch constraints](batches/296-preangle-bypass.md) ·
[B297 exact contradictory inequalities](batches/297-cubic-dual.md)

B298 uses the same exact inequality method after the fold.
Public upscale and reassignment of modulus widths are
established scale-planning tools. B299 tests their specific
impact on both the first stored word and the two-factor
consumer. B300 supplies the complementary single-word
capacity bound with a matched scalar gate.
[ELASM scale planning](https://www.usenix.org/conference/usenixsecurity23/presentation/lee-yongwoo) ·
[Grafting, Appendix D](https://opencryptology.org/2024/1014/versions/20260428T172000Z.pdf#page=19) ·
[B299 exact width replay](batches/299-first-power-width.md) ·
[B300 capacity proof](batches/300-offset-capacity.md)

B301 uses standard CRT SIMD encoding for independently
filled slots and carries the same trained head through the
two early prime drops. The equal-capacity comparison must
allow real-slot batching or a charged complex dual-lane
square. B302 executes dense BGV with fresh masks. B303 qualifies
an equal-width CI-CKKS control by varying the input scale while
retaining its existing modulus chain and scoring circuit.
These experiments apply established packing and scale techniques
to the same classifier. Practical latency and matched security
require separate comparisons.
[Smart–Vercauteren SIMD](https://eprint.iacr.org/2011/133) ·
[Conjugate-invariant CKKS](https://eprint.iacr.org/2018/952) ·
[DuetFHE, §III](https://arxiv.org/html/2611.29350v2#S3.SS1) ·
[B301 same-client phase](batches/301-full-occupancy-bgv.md) ·
[B302 native drops](batches/302-dense-native.md) ·
[B303 scale qualification](batches/303-ci-scale.md)

B344 serves ordered public gadget groups using charged temporary
key slabs and prices each contiguous upload separately from
arithmetic dispatch. File-bundle caching counts a miss for an
entire request. Block-aware caching prices retrieval or eviction
by a fixed page block. These neighboring models motivate explicit
units for the workload-specific Prune replay.
[File-bundle caching](https://arxiv.org/abs/2011.03212) ·
[Block-aware caching](https://arxiv.org/abs/2205.12249) ·
[B344 trade-off](batches/344-prune-reserved-batch.md)
