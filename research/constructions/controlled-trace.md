# Controlled exact grouped Trace after sparse modulus raise

The experiment holds the real pre-Trace ciphertext fixed and varies the
generic switching arithmetic and digit groups. The native width-two
arithmetic and the exact width-two arithmetic give the same failing
ciphertexts on three independent full-ring key draws. Exact singleton
and 14-row Trace pass. The 14-row path is faster than the exact
singleton path at this same basis and quality gate.
[Frozen design](../batches/014-controlled-trace.md) · [Independent audit](../reviews/batch-014-independent.md)

## Fixed input and exact checks

The main ring has degree 32768 and the supported workload has 128 complex
slots. Q is the same ordered 17-prime chain as the earlier refresh.
P0=72057594038321153 and the two-prime arms use P=P0×786433.
The dense ternary secret has Hamming weight 16384 and the sparse ternary
secret has weight 32. All arms consume the same NTT ciphertext produced
after the shared low bridge and exact asymmetric grouped return. The
pre-Trace hash includes the serialized coefficients and metadata.
Each block uses fresh keys and one fresh encryption of the same public
signal. The low bridge remains at Q0/P0. The lifted body uses the pinned
negative midpoint and the lifted sparse mask uses the positive midpoint.
[Exact chain, row identities and data](../../benchmarks/batch-014-trace-confirmation-m1-max.json)

The normalized phase uses the inverse of 128 modulo Q. For each Galois
element, the reference permutes coefficient indices by multiplication
modulo 2N and flips the sign on wrap across N. Every step combines the
arm's current updated ciphertext with its switched-and-permuted copy.
The reference records the current partial phase, with a separate
reference for the intended raised phase. The latter includes upstream
bridge/return discrepancies. At the last step the intended raised reference agrees with selecting
the coefficients at stride 128.

The pinned automorphism takes an evaluation key from s to σ⁻¹(s),
adds the body and applies σ to both components in the NTT domain.
B and C use the same stored rows in this orientation. For each row
the trusted harness subtracts P times s on the assigned Q limbs under
σ⁻¹(s), converts out of NTT and Montgomery form, and checks one
sampler-bounded residual across all Q and P limbs. A diagnostic-only
import supplies the nine native groups to the exact kernel. New
grouped-key generation still enforces its sufficient product cap.

For exact lowering, if the extended phase is P·v+Σ dᵢηᵢ and ρ₀,ρ₁
are the component P residues lifted into the strict centered interval,
the output phase modulo Q is v+P⁻¹(Σ dᵢηᵢ−ρ₀−ρ₁t), where t=σ⁻¹(s).
The local error is permuted by σ. Its centered coefficient norm
is bounded by (Σ||dᵢ||∞||ηᵢ||₁+||ρ₀||∞+||ρ₁||∞||t||₁)/P.
The integer quotient is exact because the residual numerator is zero
modulo P. The automated upper-bound comparison
uses actual recorded row error norms and exact integer weights. This
is a checked sample property plus a conditional mathematical bound.
[Phase, uniqueness and propagation in Lean](../../Mollu/TraceExact.lean) · [Harness](../../experiments/ckks/controlled_trace_test.go)

## Resolving the causal comparison

On each of the 21 B steps, native and exact reconstructed digits agree
on the observed inputs. Their complete QP accumulators agree. Either
lowering on either accumulator produces the same residues. At each
block, B and C have the same serialized post-Trace ciphertext hash.
Native A, B also agree with the pinned in-place Trace. The N=256
tests check exact aliasing and the same phase recurrence.

| Arm | Rows per step | Limb transforms per step | Final projection over three full-ring blocks |
| --- | ---: | ---: | --- |
| A, native one-P | 17 | 359 | 6.15e−7 to 6.93e−7 |
| B, native two-P | 9 | 209 | 73.37 to 100.84 |
| C, exact on B's realized rows | 9 | 209 | Identical to B |
| D, exact singleton two-P | 17 | 361 | 5.60e−7 to 7.26e−7 |
| E, exact cap-valid contiguous two-P | 14 | 304 | 6.96e−7 to 7.68e−7 |

A/B counts follow the pinned source. C/D/E counts use actual exact
implementation transform instrumentation. B/C's initial local centered
residual is 2.60e13–2.88e13. E's is 149–163. The largest prepared B
digit is approximately 6.49e32. No rounding contribution from reducing
the P remainder can account for this magnitude. Together with B/C
agreement and the same-basis smaller-digit interventions, the evidence
supports digit-amplified row error as the observed failure mechanism.
The D/E partitions require separately emitted row payloads and the shared
subsets use identical realized rows. These are system-entropy draws,
with no claim of fixed error across different partitions.

A separate crafted boundary test finds native and exact lift and lower
differences, including odd midpoints in the real bases. This rules out
a universal equivalence claim. The recorded EvalMod real range screen
also did not indicate which periodic phase the input represented, so
passing that diagnostic alone does not assert phase accuracy.
[Boundary regression and counts](../../benchmarks/batch-014-trace-native-boundaries.json) · [Review summary](../../benchmarks/batch-014-trace-review-summary.json)

## Matched latency, replay and limits

E won all 12 paired Trace timings across three fresh key blocks. The
median E/D ratio is 0.855550, descriptive IQR 0.850771–0.861991.
Indexed order statistics and key-level medians are in the independent
replay. The median ratios with D first and E first are 0.854869 and
0.855550. Both arms have the same output accuracy gate and use exact
division under the same auxiliary basis. Neither switches to the
previously slower division-free algorithm. There is no independent
resident-key comparison for D/E. The shared bank stores 20 rows per
Trace key. Exact Trace owns 41,680,896 coefficient scratch bytes
(39.75 MiB), including both degree-one temporaries and excluding
caller input/output, index tables and runtime overhead. The raw
kernel-scratch field excludes the rotated temporary. Process peak RSS
for the common full confirmation is 7,881,424,896 bytes and includes
suffix keys and diagnostic allocations.
[Command and raw execution metadata](../decisions/batch-014.md)

The actual upstream grouped return and exact E Trace continued through
the one-prime suffix twice on the same key block. The maximum complex
projection errors were 7.605e−7 and 5.989e−7 against the first and twice
applied clear projections. Final scale is 2³¹ and level is 2. The
second cycle drops two levels to return to the original level-zero
entry. The same raw sequence gives complex RMS, imaginary residuals,
unprojected refresh error and the public EvalMod diagnostic. This is a
grouped return and Trace followed by a one-P suffix. Native A uses a
different auxiliary basis and supplies an accuracy control. The broader
joint key transcript and a uniform projection certificate remain open.

## Follow-up on stage choices

The controlled comparison uses the pre-existing contiguous 14-row
partition. The strongest static same-basis public model also considers
all cap-valid width-two layouts. The uniform 14-row minimum-bound plan
pairs nonadjacent small primes and improves the public digit term at
the same modeled transform count. In one new full-ring draw this plan,
the best uniform 15-row plan and a stage-shaped plan all passed the
same projection gate. Their modeled work was 2128, 2261 and 2261 limb
transforms. The mixed plan improved the isolated coefficient residual
8356 versus 8771 at equal modeled work with uniform 15, but its
projection error was 7.07e−7 versus 6.82e−7. The 14-row plan costs
less and meets the gate. Keep stage-dependent selection in the public
coefficient model until there is an application bound the stronger
uniform fails. Same limb work does not establish same wall time when
wide CRT products use different native arithmetic.
[Public planner](trace-planning.md) · [Supplemental raw](../../benchmarks/batch-014-trace-plans-m1-max.json)
