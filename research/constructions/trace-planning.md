# Public coefficient-budget planning for seven Trace steps

The fixed-basis exact switch passes the controlled Trace pilot. The next
question is whether a later Trace stage can use a larger local bound to
save work, since fewer Trace sums still amplify its error. Exhaustive
planning finds a gain in the fixed-small-P coefficient model. Stronger
uniform partitions account for most of the modeled opportunity, and
allowing a larger P can eliminate the need for a stage-dependent plan
within this catalog. The coefficient budgets in this study do not certify
the application projection. [Frozen protocol](../batches/014-trace-planning-spec.md)

## Model and search

With full Q and fixed P=[72057594038321153,786433] throughout, use the
experiment's seven Galois elements and exact centered division. The
catalog enumerates every cap-valid partition into singletons and
pairs. The three smallest moduli already exceed the cap in product, so
there is no wider cap-valid group. For a given row count and auxiliary
basis, minimizing the sum of group products minus one minimizes the local
error bound derived from sampler support. Every group \(J\) has
\(\|d_J\|_\infty\le (M_J-1)/2\), and all row errors have
\(\|\eta_J\|_1\le20N\). With a fixed-weight ternary secret of weight \(H=N/2\)
and centered lowering, the public local coefficient radius is

\[
B=\frac{20N}{2P}\sum_J(M_J-1)+\frac{1+H}{2}.
\]

The exact Trace model starts with zero relative to the actual input phase.
At each step the signed permutation preserves coefficient infinity norm.
Adding the old and permuted residuals, then the new local error, gives
the recurrence \(E_{j+1}\le 2E_j+B_j\). The script checks that the resulting
bound equals the sum with weights (64,32,16,8,4,2,1) for the retained
optima. These are worst-case operator weights, without any inference about
independence, realized amplification or cancellation.
[Lean fold model](../../Mollu/TracePlanningBound.lean)

The planner first retains one best proxy layout per row count and basis.
At fixed row count there is identical work, payload, and continuation
scope under the specified model. Lowering its local radius weakly improves
the fold, so the reduction does not remove a better final cost at that row
count. The final search enumerates all \(4^7=16384\) stage assignments
without partial-state pruning. Its reported Pareto objectives are eager
key payload, additive limb-transform or gadget-product work, and the
coefficient radius. At this fixed P the first two objectives are both
monotone in total row count. Peak per-stage key payload is reported for
the selected schedule. It is outside the objective for the eager-key
frontier.

The Galois identity and prospective bank layout identify each published
bank. All stages have distinct Galois elements. Cached decompositions are
absent because the encrypted input changes after every sum. For m rows,
Q-limb count q and P-limb count p, the kernel counts
\((m+2)(q+p)\) single-limb transforms and \(2m(q+p)N\) gadget coefficient
multiplications, in addition to the fixed per-stage Q work. The same
\(2m(q+p)N\) counts coefficient words in the bank. Eager residency means
one materialized bank per stage. Logical reads count each of those words
once during its step. Peak reusable coefficient scratch is 41,680,896
bytes for this basis, including two degree-one Q temporaries and one
prefix-switch buffer set. It excludes caller input/output, index tables,
Go object overhead and diagnostics. The optimum requires the assumed
public shape-specific preparations. No measured stage-dependent runner,
runtime, residency, conversion or preprocessing cost is inferred. Mixed P
assignments are outside this model. Uniform sensitivity at the larger
reviewed bases does not assume a cross-basis conversion.

## Comparisons and disposition

Among 60 legal 14-row layouts at fixed P, the best error proxy is the
existing noncontiguous singleton/pair layout. The three pairs are
(1,5), (2,4), and (3,6) in zero-based Q indices. Using this layout uniformly
reduces the coefficient radius from approximately 3,644,885 for the
greedy 14-row pilot layout to 1,203,235, with the same 2,128 modeled
transforms and 976,224,256 eager key coefficient bytes. Thus a uniform
search changes the appropriate comparator before stage scheduling.

| Comparison at fixed P | Rows in stage order | Limb transforms | Trace coefficient radius |
| --- | --- | ---: | ---: |
| Best uniform at the frozen work budget | 15, 15, 15, 15, 15, 15, 15 | 2,261 | 1,098,224 |
| Best mixed at the same work and eager payload | 16, 16, 16, 15, 14, 14, 14 | 2,261 | 1,056,238 |
| Cheapest uniform for the modeled budget boundary | 16, 16, 16, 16, 16, 16, 16 | 2,394 | 1,044,051 |
| Cheapest mixed for the same modeled boundary | 16, 16, 15, 14, 14, 14, 14 | 2,223 | 1,069,678 |

The first comparison lowers the modeled bound by about 3.82%.
The model-only threshold in the second comparison is the exact midpoint
between the two first-comparison radii, about 1,077,231. It gives about
7.14% fewer modeled transforms than the strongest feasible uniform at
the small basis. It does not define a quality threshold for CKKS. The
same-work mixed schedule needs wider single-stage key material than
the uniform comparator, despite equal eager payload totals.

The discrete uniform search also considers P1=17367041 and 269221889.
Their best 14-row uniforms give radii 1,047,819 and 1,040,923 at
the same 2,128 transforms. Both beat the small-P mixed witness in this
model when their larger auxiliary products are allowed. Changing P
changes the public modulus and possible concrete security. The observed
native one-prime control remains a separate sample outside the
exact cap-valid catalog. Its staged pilot record has 2,513 modeled
limb transforms, an observed coefficient residual of 59,858 and a passing
projection error of approximately \(8.17\times10^{-7}\). These observations
and theoretical envelopes are different quantities.
[Controlled Trace pilot](../../benchmarks/batch-014-trace-pilot-m1-max.json) · [Exact planning artifact](../../benchmarks/batch-014-trace-planning.json)

Retain fixed-P schedule selection as conditional analytic evidence.
Prioritize the best uniform noncontiguous layout before implementing
per-stage materializations. A mixed path needs a public Trace coefficient
budget justified by the remaining stages and a precision or cost
advantage under the applicable modulus allowance. Replay the full proper
suffix and compare the resulting plan against that strongest uniform.
KLSS already covers uneven digit groupings, and Seo–Min accounts for
joint level-prefix grouping and auxiliary choice. The bounded study
extends the application of existing grouping and conservative depth
weighting without establishing new switching algebra.
[KLSS and shared-prefix precedents](../literature/rns-joint-planning.md)

## Reproduction

~~~sh
python3 -m experiments.trace_planning --trace benchmarks/batch-014-trace-pilot-m1-max.json \
  > /tmp/mollu-trace-planning.json
diff -u benchmarks/batch-014-trace-planning.json /tmp/mollu-trace-planning.json
~~~

The exact replay uses Python 3.12.12 locally. The scratch wording in the
frozen protocol was clarified to charge both degree-one temporaries and to
state the caller input and output exclusion. This leaves both frozen
theorem statements and every optimized objective unchanged.
