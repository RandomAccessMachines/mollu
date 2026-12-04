# Independent review · Batch 294 fixed-denominator powers

The transparent recurrence carries one factor of \(d\) and improves the powers supplied to the ideal factors. All seven modified power selections fail when the original integer factor geometry and output scales are applied. I reviewed `ac8a34e367f758dd7b6bef02f6ab9ce2f78aa02d` against the specification frozen at `f09b30be4611d3d85ef34983baf1a647f635ae58`. [Frozen specification](../batches/294-fixed-denominator-spec.md) · [Directed receipt](../../benchmarks/batch-294-fixed-denominator.json)

## Recurrence and scale checks

Writing \(C=dV+B\) gives the identity \(d(2(C/d)^2+\kappa)=d(2V^2+\kappa)+4VB+2B^2/d\) in the rational negacyclic ring. The integer path omits the last term and divides the rest by the next usual prime. Before division its scale is \(dS^2\). After division by \(q_i\) its scale is \(dS^2/q_i\), exactly \(d\) times the stock successor scale. At T2 the retained word is the raw numerator reduced into the smaller prefix under the sampled centered phase bound. Its scale is still \(F^2=dS_2\). The eight masks choose the powers supplied to the factors. A later retained power still needs its earlier retained predecessors internally even when the factors receive the stock versions of those predecessors. [Implementation](../../experiments/stories_b294_fixed_denominator.py)

For a factor output scale \(A\), the leading baby needs scale \(Aq_{10}q_{11}q_{12}/(S_8S_4)\). Its rescale and multiplication by T4 must align with the second baby at \(Aq_{10}q_{11}/S_8\). The corresponding lower baby starts at \(Aq_{10}q_{11}/S_4\). Both giant branches align at \(Aq_{10}\) before the final drop. These are the re-encoded integer factor scales, while both Q9 output scales stay fixed. The leading baby includes a nonzero T2 coefficient \(4c_{14}\). Its operand-to-baby scale ratio is \(S_2S_4S_8/(Aq_{10}q_{11}q_{12})\). Each retained choice multiplies this ratio by \(d\). Exact eighth-power comparisons put it in \((26,27)\) for one retained power under either factor scale. Consequently every modified input crosses the pinned scalar `MulThenAdd` guard for that term under these target scales, even before considering its numerical effect. The stock polynomial planner also simulates powers from T1 and would need explicit mixed-scale handling. The integer replay directly applies rounded scalar words, which gives this candidate a path even when the stock evaluator would refuse it. [Pinned polynomial plan](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L43-L90) · [Pinned scalar guard](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L940-L977)

## Reproduced result

I independently rebuilt the rounded powers with separate positive and wraparound convolution sums, derived the baby coefficients from the Chebyshev products, and decoded the eight rounded schedules with an 82-digit trigonometric expansion. They reproduced all rounded terminal errors and the dropped coefficients. Using ideal factors, T4/T8 and all three retained powers have respective errors `0.00043108` and `0.00040811`, below `5e-4`. With the integer factors, six modified schedules have a directed chart lower bound above `41/64`. The remaining one uses all three retained powers. Its chart is within `0.454779` and its error is `1.90774945`. Every modified schedule drops at least two nonzero encoded terms per factor. All three retained powers drop five terms per factor. The final archived control reproduces B291's directed ideal-factor and rounded-factor receipts exactly. [Full decision table](../batches/294-fixed-denominator.md)

The Python replay passed on Python 3.12.12 and macOS arm64. The receipt SHA-256 is `89b49544b0695e7708befa0ca76fb3e1167a593feede7b25f604461bf95bd43f`. The result closes the selected transparent representation with its fixed factor geometry and scale endpoints. An alternative factor layout, a different scale schedule, masked ciphertext arithmetic, and a joint security or cost comparison remain separate obligations.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b294_fixed_denominator.py --verify

python3.12 -B - <<'PY'
from fractions import Fraction as F
import json
from pathlib import Path

seed = json.loads(Path('benchmarks/batch-291-compact-factor.json').read_text())['seed']
q, f, left = seed['q'], seed['input_scale'], seed['left_scale']
d = q[13]
s2 = F(f*f, d)
s4 = s2*s2/q[12]
s8 = s4*s4/q[11]
right8 = F(f*q[6]*q[7]**2*q[8]**4) * F(q[9], left)**8
base8 = (s2*s4*s8/F(q[10]*q[11]*q[12]))**8
for target8 in (F(left**8), right8):
    assert base8 < target8
    assert 26**8 < base8*d**8/target8 < 27**8
PY
```
