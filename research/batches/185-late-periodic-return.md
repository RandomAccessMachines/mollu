# Batch 185 · Small modulus lowers the lift cost but leaves the dense transform over budget

Close the frozen small-base, late-gather construction. The exact
transport screen retains the small input phase budget and moving
the gather lowers its modeled key bytes. At degree 4,096 every
tested prime-budget floor exceeds the chosen dense-secret
reference. At degree 8,192 the one-stage canonical transform
exceeds B168's complete serialized bank even with free gathering
and one stored polynomial per key. These are gates on the
specified formats and schedules. [Frozen specification](185-late-periodic-return-spec.md) ·
[Exact replay](../../benchmarks/batch-185-late-periodic-return-screen.json)

## Transport and scalar phase

The first permitted low prime is 67,239,937. Exact nearest
representatives of the two B173 words now lie at 4,706,048 and
4,749,992. Their original gain bands remain more than twice the
allowed gain error apart. The declared 33 carries over the two
residues again force 65 crossings, so ordinary scalar arithmetic
needs depth at least seven under the frozen lift contract. The
math uses `Mollu.LiftedScalarDepth.b180_depth` and exact rational
enclosures. It keeps the granted ideal high forward switch
separate from the small-modulus projection.

The latter projects all three residue classes through the same
row product. Independent review caught the need to charge all
49,152 bounded mask terms at each output coefficient. With the
B178 row-error hypothesis, two H32 rounding terms, and incoming
error at most 2^-20 turns, the exact upper bound for the gap
error is 0.0001210554 in gap units, just below 2^-13. The
264 clear ideal rounded words, including warmup, also pass.
Actual compact receiver security, sampling and a native high
forward switch would require additional evidence. [Phase and row equations](178-module-sign-return.md)

## Moving the gather

The larger gain ring still has two bit-reversed halves.
Postponing the gather until after gain evaluation preserves
the selected outputs when each CtS half is evaluated separately.
The layout test maps all 256 gains and writes 8 or 16 repeats
inside the respective compact ciphertext. The embedding supplies
the remaining repeats needed by the 32 complex feature panels.

| Degree | Replicas | BSGS keys and rotations | Early Q9 coefficients | Late Q2 coefficients |
| ---: | ---: | --- | ---: | ---: |
| 4,096 | 1, replication granted | 79 keys, 134 rotations | 569,507,840 B | 62,128,128 B |
| 4,096 | 8 | 84 keys, 150 rotations | 605,552,640 B | 66,060,288 B |
| 8,192 | 1, replication granted | 87 keys, 144 rotations | 1,254,359,040 B | 136,839,168 B |
| 8,192 | 16 | 116 keys, 214 rotations | 1,672,478,720 B | 182,452,224 B |

These are exact counts over the independently selected
power-of-two baby-step widths with fully stored one-P singleton
keys. They concern the gather alone. The two phase halves still
need a full dense canonical CtS under the frozen implementation.
The 64,493,158 B B168 control includes the encrypted value product
and release.

## Modulus and full canonical CtS

| Degree | Gather rescale | CtS rescales | Minimum log2 joint product | Reference limit |
| ---: | ---: | ---: | ---: | ---: |
| 4,096 | Free | Free | 180.607 | 106 |
| 8,192 | Charged | One | 230.904 | 214 |
| 8,192 | Free | Two | 230.904 | 214 |
| 8,192 | Free | One | 210.795 | 214 |

All comparisons use exact products of the smallest distinct
NTT-compatible primes and include one compatible wide value
prime and one P. The last row passes this optimistic bit
screen. Its top input is Q9. The dense inverse transform's
functional producing one real coefficient has a nonzero
coefficient at every input slot. With complex input `z_j`
and `ζ_j` the paired primitive roots, the functional at
coefficient `i` is `Re(Σ_j ζ_j^(-i) z_j)/4096`. A native
direct or two-step diagonal evaluation must therefore cover
all 4,096 slot shifts. When one evaluation term uses at most two
directly keyed shifts, the key set with identity must cover the
group through its unordered sums. Ninety elements produce at most
4,095 such sums. At least 90 nonidentity keys are required.

Lean checks that finite covering implication. At Q9 and degree
8,192 the 90 required rotations cost at least 64,880,640 B even
under the favorable one-P, one-row, one-stored-polynomial format.
Charging the known original B166 roles gives 68,289,136 B before
the compact or wide continuation. The usual power-of-two BSGS
uses at least 126 distinct shifts. The cost argument allows
overlapping baby and giant banks in its lower bound. Longer
paths and transforms customized to a restricted sparse input
are different contracts. [Lean cover](../../Mollu/RotationPairCover.lean) ·
[Sparse layout contrast](https://opencryptology.org/2026/1023)

## Reproduction

Run on CPython 3.12 with the tracked receipts. No native
timing was needed for this storage and modulus decision.

```sh
python3 -B -m experiments.late_periodic_return |
  diff - benchmarks/batch-185-late-periodic-return-screen.json
```

A surviving avenue needs to change the transform or nonlinear
representation. SWIFT's parallel harmonics exploit repeated
inputs and a different multiplicative-depth model. A direct
character evaluation can avoid the arbitrary lifted scalar
vector entirely. Price the whole protected character calculation
and exact value release before trialling either direction.
[SWIFT](https://opencryptology.org/2026/1163) ·
[SPRU](https://eprint.iacr.org/2025/651)
