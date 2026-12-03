# Batch 163 · Fuse the three shifted traces

Frozen 2026-12-03 KST at `7d07bcc` after independent derivation
and immediately before implementing the fused arm. B162's
initial execution placed the group shift before the trace.
That program removes the nonzero group residue classes. Its
failure is archived separately. The corrected comparator first
shifts every group by `X^-7`, applies its trace and then shifts
by `X^j` for group `j`. Recheck the corrected comparator at
both degrees before interpreting this fusion.

Let `g=1+N` and `h=1+N/2`. For `σ_a(X)=X^a`, the two-step
trace uses `H={1,g,h,hg}` modulo `2N`. The target packing is

```
sum_j X^(j-7) sum_(a in H) σ_a(c_j)
= sum_(a in H) σ_a(sum_j X^(a^-1(j-7)) c_j).
```

Let `S_a` denote each inner sum. Evaluate
`S_1 + σ_g(S_g) + σ_h(S_h + σ_g(S_hg))`. Only three
automorphisms are needed, with the same two Galois keys as the
separate two-step traces. For each of `a=1,h`, pair the inner
sum with the one at `ag`: the middle exponent is even and
the other two exponents are odd. The corresponding unrotated
sums are `even+odd` and `even−odd`. This shares the monomial
products and uses six in total. The coefficients before the
torus multiplication carry `4*m`. The same `−10` alignment
as B162 applies. The realized switch errors and cost may differ.

Freeze `Mollu.AlignedTorus.fuse_trace4` as the ideal finite
algebra identity for two ring endomorphisms. For each of four
endomorphisms, assume the encoding multiplier maps to the
requested output multiplier. State equality between summing
the weighted traces and evaluating the three-automorphism
factorization. The instantiated monomials and subtraction
optimization have separate executable checks.

Test the fused and corrected two-step comparators on the same
realized B159 dot ciphertexts under B162's q, t, row grouping
and signed phase budget. Run a small fixture and then four
independent full-ring blocks in AB/BA/AB/BA order with the
disjoint warmup. Require the same exact modular outputs and
all torus phase gates. Report actual separate timings for
the common dot and the two conversions. Report the one-pair
payload and consumed keys. A fully packed nonlinear output
is outside this test.
[B162 corrected comparator](162-packed-gain-ingress.md) ·
[Geelen slots-to-coefficient transforms](https://eprint.iacr.org/2024/153)

## Corrected interpretation before the next run

The initial formula above accidentally placed `X^-7` outside
the trace with the group weights. Its native run missed every
target. Keep `d_j = X^-7 c_j` inside each automorphism, and use
weight `X^j`. The inner term is `X^(a^-1*j−7) c_j`.
For `a` and `ag`, the sign therefore depends on the parity of
`j`. Groups zero and two form the shared even contribution.
Group one forms the odd contribution. Use their sum and
difference in the paired inner reductions. The abstract Lean
identity applies to the centered inputs `d_j` with weights
`X^j` and retains its original interface. An independent
negacyclic oracle checked the corrected identity at every
coefficient for degrees from 8 through 16,384 before the
corrected native check.
[Initial failure](../../benchmarks/batch-163-uncentered-fusion-rejected-full.json)

## Outcome

The corrected fused pack passes every slot-view check in the small
fixture and all four independently keyed full blocks. Both arms
produce one 262,144 B shared ring pair with the same two active
Galois keys. The fused schedule uses three automorphisms to the
two-step comparator's six. The conversion medians are 5.026 and
8.8105 ms, respectively. Fusion uses less CPU in all four paired
blocks. Peak observed gap error remains near `1.00713e-7` for both.
The common three products cost about 9.8 ms. The median paired
ratios are 0.570287 for packing and 0.796200 for the dot plus
packing. Median allocation churn grows from 1,324,896 to
2,368,592 bytes. The experiment did not measure peak residency.
The role of fusion is to remove work before a packed functional
stage. No such nonlinear stage or final projection is timed in
this result.
[Corrected full raw](../../benchmarks/batch-163-fused-full-raw.json) ·
[Formal fusion](../../Mollu/AlignedTorus.lean)
