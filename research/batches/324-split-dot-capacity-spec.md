# Batch 324 · Frozen split-field dot capacity

Frozen 2026-12-04 KST from `05079675e152bb14fd3e96013588897e5dca43c0`.
Over a field K, write the raw dot output at index o as
`sum_h x(gain(o,h)) * y(right(o,h))`. The gain indices must be
distinct within each output. Every right index must appear at
some output and term. Across outputs the gain indices may repeat.

The evaluator receives a linear sketch S of the right input y with
m field coordinates. Give its decoder the full left input x and
arbitrary computation on x and S(y). Demand exact recovery of every
raw dot for every x and y in their vector spaces. Prove that m is
at least the cardinality of the right index set. This bounds a
separated bilinear schedule whose product slots consume one linear
right factor each, after removing affine offset paths. It applies
regardless of the linear maps used to prepare or combine product
slots. It does not price a circuit with a further right-dependent
input to the decoder.

Instantiate two branches, 32 queries, 64 features and eight heads.
Give the two branches a shared left operand and independent right
operands. This requires 32,768 sketch coordinates, or four
degree-8,192 fully split product vectors or eight degree-4,096
vectors. A single raw branch requires half as many in this model.
For unequal nearest-even binary precisions c < f operating on
independently variable raw right words, the pairs at inputs
`2^-f` and `2^-c` are `(0,1)` and `(1,2^(f-c))`.
Check that these span two coordinates over any field. This
justifies product-span independence for the declared local domain
of the dot model. A fixed set of correlated public fixture rows
does not imply that domain.

The result concerns both raw dot states. A branch needed only
through its square or a later nonlinear output is outside this
linear-recovery comparison unless the schedule actually
materializes that dot. Shared right quantizers, nonlinear access
to the right operand, nonsplit extension slots, mixed-modulus
packing and approximate recovery require different arguments.
Slots are field coordinates. Modulus selection, keys, traffic,
cryptographic error and CPU timing have separate gates.
[B266 split slots](266-bgv-row-pair-spec.md) ·
[Tensor flattening, §2](https://people.tamu.edu/~jml/simonsclass.pdf#page=32)
