# Batch 018 frozen consumer-demand model

Frozen on 2026-12-02 from Batch 017 head `878a0a3`.

Each inventory identity denotes a compatible realized material family.
Identity validation covers the secrets, ring degree, ordered Q and P,
orientation, decomposition, representation, and realized parent
material. Integrity hashes of a full file and its derived compact file
identify the respective artifacts. They can refer to the same family.
The manifest adapter supplies these identities to the planner.

A consumer demand is a pair of a family and a prefix count. Count zero
is the unused state. Consumer level $L$ requires count $L+1$. A cap
admits a consumer if the requested count is at most the cap. Its prefix
support applies at the consumer's existing level on both paths. For one-P singleton keys,
the fixed-level arithmetic obligation is the existing
`NativeKeyPrefix.prefix_accumulator_and_switch`. For the grouped
choices in this model, selecting the key costs its complete validated
representation. A missing family has available count zero.
[Fixed-level arithmetic specification](017-native-key-prefix-spec.md)

`Satisfies uses cap` checks every declared consumer. `required uses`
is the pointwise maximum of the selected demands, with zero when there
is no use. `storage inventory bytes cap` sums each family's charged
coefficient bytes once over the finite inventory. The accounting
assumes monotone per-family costs. It charges zero in the unused state
for the deployed model. For expanded native one-P singleton material
at degree $N$, the cost at count $c$ is $16N c(c+1)$ bytes. For
non-restrictable material the supported curve charges the entire
object when used.

```lean
theorem required_le_iff {Key : Type*} [DecidableEq Key]
    (uses : Finset (Key × ℕ)) (cap : Key → ℕ) :
    (∀ key, required uses key ≤ cap key) ↔ Satisfies uses cap

theorem required_min_storage {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (uses : Finset (Key × ℕ))
    (available cap : Key → ℕ) (bytes : Key → ℕ → ℕ)
    (fits : Satisfies uses available) (covers : Satisfies uses cap)
    (monotone : ∀ key ∈ inventory, Monotone (bytes key)) :
    Satisfies uses (required uses) ∧
      (∀ key, required uses key ≤ cap key ∧ required uses key ≤ available key) ∧
      storage inventory bytes (required uses) ≤ storage inventory bytes cap
```

The seven-step schedule joins the fixed suffix, bridge and return
consumers with the selected Trace consumers. `Eligible` requires
this use set to fit the inventory bounds. `scheduleCost` prices its
least sufficient cap. `select` scans the existing complete executable
Trace enumeration through the math library's finite minimum selector.
Tie order is outside the claim.

```lean
theorem select_min_demand {Key : Type*} [DecidableEq Key]
    (inventory : Finset Key) (available : Key → ℕ)
    (fixed : Finset (Key × ℕ)) (trace : Fin 7 → Bool → Key × ℕ)
    (bytes : Key → ℕ → ℕ) :
    match select inventory available fixed trace bytes with
    | none => ∀ schedule, ¬ Eligible inventory available fixed trace schedule
    | some schedule =>
        schedule ∈ TraceSchedule.catalog ∧ Eligible inventory available fixed trace schedule ∧
          ∀ other, Eligible inventory available fixed trace other →
            scheduleCost inventory fixed trace bytes schedule ≤
              scheduleCost inventory fixed trace bytes other
```

The replay adapter reads normalized material indices, measured or
shape-derived per-family price curves, fixed demands, and two demands
per Trace step. It checks that each curve starts at zero and is
nondecreasing within its supported prefix. The price function extends
the final value constantly beyond that range, while eligibility and
the replay parser enforce the availability bounds. It evaluates the
proved closure and pricing functions for every schedule and compares
the table with a separate manifest-derived exhaustive oracle.
The upgrade witness uses a suffix count of 15 and a native first-step
count of 17 for the same family.
The cost rises from 120 to 153 MiB. A grouped first step leaves that
suffix family at 120 MiB and adds 133 MiB for separate material.

The theorems are about the declared consumer set and byte functions.
Caller-level discovery, serialized identity validation, allocation,
arithmetic correspondence, execution overhead, precision and security
are separate implementation or experimental obligations.
