# Batch 014 public Trace planning protocol

Frozen on December 2, 2026 KST after the full Trace pilot, before optimizing
stage assignments. Base batch uses N=32768, full ordered Q, seven
successive Galois steps and P=[72057594038321153,786433]. The optimization
starts from the actual pre-Trace phase and covers only added error. It
has no application error certificate. No private phase or observed row
error is available as a planning input.

Enumerate every cap-valid partition into singletons and pairs at the
exact fixed P. At a given row count keep the smallest sum of (digit
modulus minus one). Every alternative at that count has the same
sequential coefficient access model, number of limb transforms, and
key-row payload. Distinct Galois steps always require distinct keys.
There are no shared decompositions or cross-step key identities in this
model. Apart from the current/result ciphertext and declared temporary
buffers, stages keep no separate live ciphertext state. At each stage choose any of the
resulting minimum-bound row counts. Use the exact-division Trace kernel
operation counts for the work objective. Charge the full path's key
coefficients as resident payload and as one coefficient read per use.
Peak scratch includes one reusable exact-switch buffer set and the two
switch and rotation temporaries at the common fixed basis. It excludes
caller input/output coefficients and the Galois lookup tables. Other allocation, cache and residency effects
are outside the model.

The phase error recurrence gives a conservative bound by iterating
a ← 2a + B_j, starting at zero. Each B_j is the exact singleton/pair
digit bound with row error L1 support 20N and centered lowering bound
(1+N/2)/2, without estimating cancellation. Compare the complete Pareto
envelope of all stage assignments to all uniform row counts at the same
fixed basis. Give one fixed-work comparison at seven times the best
uniform 15-row work, and give a budget boundary witness if the
envelopes cross. These bounds measure coefficient units at Trace only.

For discrete uniform parameter sensitivity, search the previous two
larger exact auxiliary bases as well. Include the observed native
one-P reference separately. No cross-basis mixed implementation is
assumed. A larger auxiliary product may change security and is not
equivalent under a fixed public modulus allowance. The planner stops
with the exact result and a decision whether implementation is
justified. It will not tune against any observed confirmation outputs.

Freeze the formal recurrence target in a rational coefficient-bound
model. For `step a e = 2*a+e` and
`envelope es = es.foldl step 0`,

```lean
theorem envelope_append (xs ys : List ℚ) :
    envelope (xs ++ ys) = (2 : ℚ)^ys.length * envelope xs + envelope ys

theorem envelope_mono {xs ys : List ℚ} (h : List.Forall₂ (· ≤ ·) xs ys) :
    envelope xs ≤ envelope ys
```

The monotonicity statement applies to same-length paired error radii.
Replacing a layout by a same-row lower-bound layout uses this monotonicity
and the model's identical continuations. The final assignment search
is exhaustive and prunes no continuation states.
