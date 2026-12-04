# Batch 278 · Short scalar schedule specification

Frozen on 2026-12-04 from b240a15 before scale replay. Retain N16384,
the ordered B277 Q0/Q1 prefix and the thirteen least compatible
appended primes, ending at Q14. Use the original auxiliary prime
9007199252840449. This leaves one CtS prime at Q14, scalar input
at Q13 and the five-plus-three-plus-four level schedule's intended
output at Q1. Count the complete QP product exactly against the
existing ordinary 430-bit reference.

Take degrees zero through 28 of the exact B268 cosine at archived
profile index 47. Preserve its K18 interval, 1/4 shift, and three
double-angle constants. Follow it by the frozen B272 degree-15
F40 monomial polynomial. For each integer log F from 18 through
23, keep the input and requested final scale at F and use the
stock CKKS mod1 backwards scale recursion. Use the stock
Paterson–Stockmeyer power splits, lead branches, baby ordering
and scalar scale checks for both polynomials. Compare powers using
exact positive eighth powers of scales when a square-root scale
appears. Report the first failed guard by stage, baby and power,
and all independently modeled guards. Include the degree-63 B277
case as a known-failure control for the simulator.

The gates are structural modulus feasibility and the scale
inequalities needed by the stock evaluator. An exact equality
encounters a separate native integer-scalar branch. Do not treat
it as a strict pass without accounting for the branch. Entry data,
CtS accuracy, key-switch noise, constant quantization, realized
backend output and downstream error remain separate obligations.
This batch uses no keys or encrypted operations. No scale outside
the declared roster and no other modulus geometry are tested.
