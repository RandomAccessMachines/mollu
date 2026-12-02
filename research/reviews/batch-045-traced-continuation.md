# Independent review of Batch 045 traced continuation

Direct contraction gives the same retained ciphertext components as the
two materialized extension implementations. It was the fastest arm in
all six key blocks at both measured widths. The continuation is a second
square of the realized encrypted phase. Inference accuracy and total
deployment cost require a separate trained model run.
[Frozen specification](../batches/045-traced-continuation.md) ·
[Timing receipt](../../benchmarks/batch-045-traced-continuation-m1max.json)

## Algebra and implementation

Let $R=\mathbb Z_q[Y]/(Y^n+1)$ and $A=R[X]/(X^m-Y)$. The variable
$Y$ is a unit, so $X^{-j}=Y^{-1}X^{m-j}$ for $0<j<m$.
Writing $\pi_0$ for the coefficient of $X^0$, the weighted product
projects as

$$
\pi_0\!\left[\left(\sum_i C_iX^i\right)
                \left(\sum_j w_jD_jX^{-j}\right)\right]
=\sum_j w_j C_jD_j.
$$

The exponent $i-j$ has magnitude below $m$, so only $i=j$
contributes to grade zero. The projection is $R$-linear, including in
the case where $m$ is a nonunit. With secret $s$ in $R$, each
$s^k$ factors out, which proves the component identity and preserves
the phase through the next square. For a fixed secret
$S=\sum_j S_jX^j$, commutation with $\pi_0$ for every mask forces
$S_j=0$ when $j>0$. In fact $X^{m-j}$ has zero head and its
product with $S$ has head $Y S_j$. This explains the full-secret
failure witness in the receipt.

The Lean file proves the base-linear phase identity, the contracted
quadratic phase identity and the universal unital projection
obstruction. That last theorem quantifies over all multiplication
operands, with a separate nonbase-secret example. The executable
model checks the signed reciprocal indexing and the degree-four
continuation. The 48-case Python receipt replayed byte for byte. An
independent small-ring calculation checked 60 cases at several
dimensions, including composite moduli with noninvertible $m$,
with the same projected coefficients and degree-four phases.
[Lean statements](../../Mollu/TraceContinuation.lean) ·
[Exact receipt](../../benchmarks/batch-045-traced-continuation-exact.json)

The coefficient path transforms the materialized products back to
coefficients and transforms the extracted rows onto the base roots.
The evaluated-root path instead averages the $m$ extension evaluation
points whose $m$th power is the same base root. Each fiber has the
form $r\langle\zeta_m\rangle$. The average of $X^j$ across it is
zero for $0<j<m$ and one for $j=0$. Thus the average gives the
same base evaluation whenever those roots are available and $m$
is invertible modulo the limb prime. The tested parameters use two
primes supporting the required roots. The code tests every fiber
cardinality and evaluates both forms on the same realized encrypted
rows. All limbs of the three projected components agreed. Decrypting
the retained phase and its square confirms exact modular evaluation
of the noisy input phases.
[Go projection and correctness checks](../../experiments/quantized/traced_continuation_test.go)

## Measurement

The base degree was 4,096 with exact primes 4,398,044,938,241 and
4,398,043,496,449 and no special-prime basis. Each width used six
fresh secret keys and all six arm orders. Within a block all three
arms consumed the same ciphertexts and weights. Each arm had two
warmups and eight measured repeats, giving 48 observations per arm
at each width. The elapsed span includes contraction, any internal
extension materialization and the degree-four square. Client
encoding, encryption, transport, decoding, root-table preparation
and initial workspace allocation sit outside the interval. The
single-process timings are diagnostic.

| Extension width | Direct median | Coefficient projection median | Root averaging median | Paired coefficient / direct | Paired roots / direct |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 4 | 0.258 ms | 3.280 ms | 2.417 ms | 12.685× | 9.373× |
| 16 | 0.799 ms | 13.157 ms | 9.707 ms | 16.457× | 12.139× |

The time columns pool the 48 samples. The ratios are medians of the
six within-key median ratios. Their ranges are 9.986–12.762 and
7.254–9.421 at width 4, and 16.094–16.496 and 11.879–12.185 at
width 16. Serialized inputs total 525,624 B and 2,102,496 B,
respectively. All three paths produce the same 328,086 B base-ring
degree-four object and use zero evaluation-key bytes.

The direct contraction uses two base coefficient polynomials of
scratch, or 131,072 B. The materialized paths use seven extension
polynomials and one base polynomial, or 1,900,544 B and 7,405,568 B
at widths 4 and 16. The active root-index tables add 262,144 B and
1,048,576 B. These counts cover contraction scratch. The shared
extension object allocates its root indices even when the coefficient
path runs. Output storage, the continuation workspace and allocator
overhead are separate from the scratch counts. Root averaging
removes the final transform pair per component and retains
the input transforms and extended products. The extension arms
compute both mixed products. A square-specialized implementation
could double one mixed product after projection, as the direct arm
does. The measured comparison covers these implementations.
[Timing receipt](../../benchmarks/batch-045-traced-continuation-m1max.json) ·
[Timed code](../../experiments/quantized/traced_continuation_test.go)

## Exposure and workload boundary

Independent uniform masks and independently sampled errors in the
$m$ grades give $m$ base-ring RLWE samples per input shard under
one common secret. The coefficient layout is an invertible way to
display that vector of samples. RNS limbs represent the same samples
modulo the composite modulus. The secret dimension used in any
screen is $n$, and the exposure count must include all shards that
reuse the key. The algebra establishes this transcript without
establishing concrete hardness. The measured kernel publishes no
evaluation keys. Any relinearization or rotation material added
to a deployment changes the exposure accounting.

At fixed degree 4,096 and two limbs the exact screen counts
131,072 coefficient bytes per affine input. One low-occupancy
64-feature request costs 8,388,608 B with 64 direct columns versus
131,072 B for the modeled single slot-packed input. In the
screen's standard real-per-slot capacity model, sending $m$
rows of $64/m$ features requires
$m\lceil(64/m)W/2048\rceil$ ciphertexts at query width $W$.
This is at least $\lceil64W/2048\rceil$. The row layout can
recover the packing capacity at large width. A real CI-CKKS
control offers 4,096 real slots at the same nominal degree and
needs its own numeric and security profile.
[Input-only screen](../../benchmarks/batch-045-traced-continuation-exact.json)

The Batch 044 modulus and terminal accuracy certificate are
insufficient for an unchanged second square of the Batch 040
scores. The first score radius of 21,267 permits a square of
452,285,289. That exceeds the centered range of both old
plaintext primes. For CKKS, the worst-case bound through an
unscaled square includes $2B|\epsilon|+\epsilon^2$. With
$B=21,267$, keeping that bound below 0.25 requires first-layer
error below approximately $5.88\cdot10^{-6}$. A full comparison
needs the actual learned second-layer ranges and error budget.

Take direct or blocked feature columns forward as the strong
contraction control. Evaluate the same learned two-stage model
under integer and real CKKS profiles before interpreting the
zero-key kernel as an inference speed result. Gentry–Lee already
gives the reciprocal trace and base sample representation. MOAI
supplies a direct CKKS column-packing precedent. HERMES is a
comparison for paid conversion when the input starts in another
format. [Gentry–Lee §§3.3–3.4](https://opencryptology.org/2025/1935/versions/20260428T172000Z.pdf) ·
[MOAI §3](https://opencryptology.org/2025/991/versions/20250607T061600Z.pdf) ·
[HERMES](https://opencryptology.org/2023/1244/versions/20260428T172000Z.pdf) ·
[Kim–Song CI-CKKS](https://eprint.iacr.org/2018/952)
