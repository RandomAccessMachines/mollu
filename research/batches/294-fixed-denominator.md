# Batch 294 · Fixed-denominator feedback fails at the factor boundary

Retaining one common denominator preserves the phase
correction in the transparent power recurrence. Two of
seven modified choices pass with ideal factors. All seven
fail after restoring the original integer factor schedule
and scale endpoints. The result closes this unchanged-factor
variant before an evaluation-key bank is issued.
[Frozen protocol](294-fixed-denominator-spec.md) ·
[Exact receipt](../../benchmarks/batch-294-fixed-denominator.json)

## Power recurrence

Let d = 86,867,969 be the first divisor. Keep the stock
integer word V at scale S together with a corrected word C
at scale dS. Define B = C − dV. The numerator for the next
Chebyshev square is formed as d(2V² + κ) + 4VB, where κ is
the original rounding of −S². The exact scaled square of
C/d differs by 2B²/d. Each later power divides by the same
next prime as the stock path and still carries only one d
in the physical scale. The exact oracle checks the
negacyclic identity and centered headroom at both ends
of every drop. The first corrected T2 reuses the unrounded
square and removes the old first modulus in the phase model.
This never asks a later key to divide by d.
[B293 fixed-scale counterexamples](../reviews/batch-293-independent.md)

## Actual downstream obligation

All arms retain both original factor output scales, three
double angles, ideal F40 evaluation and 20 archived queries.
The control reproduces both B291 endpoints exactly. The seven
candidate arms use the selected modified powers at their actual
scales and recalculate the factor literals. The chart decision
uses directed lower and upper enclosures at 41/64. Error
decisions use squared rational bounds and the unchanged
5e-4 terminal gate.

| Retained powers | Ideal-factor maximum error | Rounded-factor decision |
| --- | ---: | --- |
| none | 0.02701472 | Error 0.02739097 |
| T8 | 0.00231622 | Outside chart |
| T4 | 0.02787304 | Outside chart |
| T4 and T8 | 0.00043108 | Outside chart |
| T2 | 0.02661137 | Outside chart |
| T2 and T8 | 0.00210012 | Outside chart |
| T2 and T4 | 0.02746986 | Outside chart |
| T2, T4 and T8 | 0.00040811 | Error 1.90774945 |

All three retained powers leave the rounded chart within
0.454779, below its limit. The terminal error still reaches
1.90775. Five nonzero terms per branch round to zero,
including the T2 term in each of the four baby polynomials.
The physical scale correction is sufficient for the ideal
factors and incompatible with their existing integer
parameterization on this fixture. Changing the factor
geometry, scale placement or chart would require a new
intervention.

The independent exact scale calculation also shows that
each modified choice exceeds the leading baby scale guard
in both factors. A single retained power already makes the
required T2 operand scale more than 26 times the accumulator
scale at that boundary. The replay permits those integer
encodings to diagnose their effect. The unmodified native
scalar operation would reject that scale combination.
[Independent calculation](../reviews/batch-294-independent.md)

To use this representation, an encrypted evaluator would
also have to retain the original power, consume a V·B
product at each of the next two stages, and account for
degree reduction, key material and both output resolutions.
The integer model grants the needed phase lifts. It does
not establish a native mixed-scale plan, mask correspondence,
sampled encrypted error, security, runtime or residency.

## Reproduction

Use Python 3.12 and the B291, B289 and source manifests that
the script checks by digest. The numerical gate depends on
directed rational enclosures. Binary64 displays are descriptive.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b294_fixed_denominator.py --verify
```
