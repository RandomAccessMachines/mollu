# Reuse the resident first Trace key

## Hypothesis

For the fixed prefix and bases, replace only the first grouped rotation
with the full-prefix native rotation already supplied to the suffix.
Test whether the resulting deployment retains a useful two-cycle
latency or storage advantage against optimized native Trace. A failing
paired precision gate, an extra deployed grouped key, or a timing
regression against native would reject the corresponding property.
All arms in the main follow-up share one realized P0 return.
[Frozen protocol](../batches/016-cpu-protocol.md)

## Operation and material

The first Galois element at ring degree 32768 and 128 complex slots
is 15873. The suffix uses that native key for repack at Q level 14
and StC at level 6. Its existing Q level 16 and P level 0 allocation
also supports the first Trace use. The manifest checks the ordered Q
basis, native row encoding, orientation, compatible shape and actual
serialized SHA-256. It publishes the first grouped key to B alone.
C loads the same native bytes that serve its suffix, the six remaining
grouped rotation keys, and the applicable one-row return and common
keys. Full Q modulus primes and NTT primitive roots match for the
native-first to grouped handoff. Trace carries the reduction in the
Q domain throughout the chosen schedule.
[Manifest](../../experiments/ckks/minimal_pipeline_keys_test.go) ·
[Mixed evaluator](../../experiments/ckks/minimal_pipeline_mixed_test.go)

Let $u$ be the intended raised phase and $v$ the actual one. Both Trace
paths first multiply by the inverse of the gap, 128 modulo Q for the
full fixture. For each Galois element $g_j$, $sigma_j$ sends a coefficient
at index $i$ to index $ig_j\bmod 2N$ with the negacyclic sign on wrap.
The local rotation obeys $\operatorname{phase}(r_j)=\sigma_j(v_j)+\delta_j$.
The evaluator adds it to the current ciphertext. Thus the ideal
operator is $A_j=I+\sigma_j$ and the residual recurrence is
$e_{j+1}=A_j(e_j)+\delta_j$. The final residual is $A_6\cdots A_0 e_0$
plus each $\delta_j$ propagated through its remaining tail. The
centered coefficient infinity norm gives $\|A_j\|\le2$ by signed
permutation and the triangle inequality, with weights $64,32,16,8,4,2,1$
on the local terms. The constant coefficient witnesses the factor
two on small enough lifts. These are conditional coefficient bounds.
$e_0$ is the error after modular normalization, whose centered norm
can be much larger than ordinary division by 128 would suggest.
No uniform decoded complex certificate follows.
[Lean arithmetic](../../Mollu/TraceSchedule.lean)

## Exact cost decision

For one-P return, write $b=1$ if the overlap is grouped and let $k$
count grouped choices at the other six positions. The coefficient
union costs $3988+133b-20k$ MiB. A two-P return at the same grouping
adds 0.5 MiB. At fixed bases the switch trace uses 359 native or 304
exact grouped limb transforms per step. The search derives the actual
key identities from compatible Batch 015 serialized receipts and counts
both coefficient and serialized bytes. It checks all 128 schedules
for each fixed return basis and retains both memory/transform frontier
points. Schedule 0111111 uniquely minimizes the resident union, while
1111111 minimizes transforms and the old Trace-only key cost. The
existing fixed-basis digit-width planner did not model suffix reuse.
A marginal planner agrees with exhaustive search here because each
nonresident choice has its own distinct material. Cross-step reuse
would require a different dependency model.
[Exact oracle and full catalog](../../benchmarks/batch-016-trace-schedule-oracle.json)

The one-P mixed result saves a predicted 120 MiB relative to native
and has 2,183 limb transforms per cycle. The strongest all-grouped
point has 2,128. The full-prefix 10% payload threshold is 3,589.2 MiB.
No schedule in this catalog reaches it. These are union and operation
counts. Logical reads charge a whole key at each use, while actual
resident heap, scratch, cache and process RSS remain separate.

## Concrete correspondence

The exact grouped path reconstructs two canonical residues with
$k=((a_1+p_1-(a_0\bmod p_1))p_0^{-1})\bmod p_1$ and
$r=a_0+p_0k$. Lean establishes the canonical interval and both
limb congruences given the inverse equation. For the actual odd
product $P$, the branch $r>\lfloor P/2\rfloor$ selects $r-P$,
which gives $-P<2\rho<P$. The coprime CRT handoff gives the
representative congruence and exact divisibility of $u-\rho$,
feeding the coefficient premises of `lower_integer_phase`.

The Go implementation represents the reconstruction as an unsigned
two-word product and carry. Given canonical limbs and $k<p_1$,
$r<P=p_0p_1$ fits the two words. Strict centering uses the same
floor midpoint and negates the upper representative by taking its
unsigned magnitude. Reducing the high word by the target modulus
makes the subsequent one-word division safe. Every prime is below
$2^{57}$. The residue subtraction step uses a sum below $2^{58}$,
and the canonical reconstruction is below $2^{114}$, within the
unsigned two-word range. The focused test
compares the actual selected lift and lowered component against
independent big integer arithmetic at positive and negative
midpoints, wide boundaries, and multiple Q-limb quotient witnesses.
Go runtime canonicality across INTT, word arithmetic, forward NTT,
Montgomery conversion and residue-array indexing remain refinement
obligations. The signed reference also checks both ciphertext chains
and all seven local recurrence identities on the recorded fixture.
[Frozen theorem interfaces](../batches/016-trace-theorems.md) ·
[Word-boundary differential](../../experiments/ckks/trace_schedule_centering_test.go)

## Security and novelty

Each worker releases the dense-to-sparse low row and one actual
aggregate return, plus its own mixed or same-basis Galois payloads
and the common relinearization key. Record source and inverse-target
secret identities, Q/P bases, levels, coefficient encoding, and
material hashes. Reusing native 15873 adds no new public key row.
Both auxiliary bases, related rotations, the bridges and the
aggregate error law remain in the joint analysis. Different worker
manifests can coexist at the trusted experimental issuer, which
saw the union. Sampled success establishes no uniform precision mode
or joint security result. The certified refresh catalog remains empty.

KLSS §4.1 permits arbitrary unequal digits. Seo–Min §§VII–VIII
share prefix grouping and select auxiliary bases. Here the
intervention is a workload-specific choice of already available
material within one Trace. The contribution is a tested workload-specific schedule, with
prior-art priority unestablished. Level-aware key derivation and per-consumer prefix
capping are separate interventions. [KLSS](https://eprint.iacr.org/2023/413) ·
[Seo–Min](https://doi.org/10.1109/ACCESS.2025.3610909) ·
[Level-aware switching](https://eprint.iacr.org/2023/1328)
