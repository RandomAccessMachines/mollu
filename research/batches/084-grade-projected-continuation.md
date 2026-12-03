# Batch 084 grade-projected coefficient lookup and its secret dimension

Freeze the claim on 2026-12-03 KST at `8083cb2` after the exploratory
screen and before writing the replay. Let `N = mB` be a power of two,
let `Y = X^m`, and embed `F_T[Y]/(Y^B+1)` in `F_T[X]/(X^N+1)`.
Use `T = 11057`. The proposed continuation uses a secret in this
base ring, one encrypted unit monomial `c_u X^a_u` per token, one
skewed public table operand `W`, and projection `π₀` onto exponent
grade zero. Its next consumer expects the exact 64 quantized
features at fixed base coefficients with zero padding. Common
scalar words or signs in the monomial are allowed, including a
different nonzero `c_u` per token. The range contains all 512 token
IDs. Compare `N = 32768` with the [whole-layer control](082-matched-first-layer-special-basis.md)
using the actual [quotient W2](079-output-residue-quotient.md).
This screen evaluates structural feasibility and a finite sample model.

If `a_v ≡ a_u (mod m)`, grade projection is base-linear and
`π₀(c_v X^a_v W) = (c_v/c_u) Y^((a_v−a_u)/m) π₀(c_u X^a_u W)`.
A power of `Y` is a signed coefficient permutation. Thus one grade
can serve only one orbit under signs, permutations, and nonzero
field scalars. Canonicalize a row by scaling each possible nonzero
absolute residue to one, sorting its centered absolute residues,
and taking the lexicographically least representative. The set of
normalizing scalars is unchanged modulo a sign under the orbit
action. Fixed zero padding extends every signature equally. Count
distinct signatures on the B077 first-token table and on position
one after public BOS, with one private current token. The latter
uses both logits, the actual GQA and RoPE, both RMSNorms, both
residuals, and the checkpoint FFN. Quantize the final features to
units of `2^-10`. Bind the checkpoint and B077 table by SHA-256.
Independently match the existing pinned C values for the ordinary
normalized FFN inputs, gate and up projections, and FFN result on
the eight fresh B054 BOS-to-token transitions. Require `2e-6`
maximum error at those checks. Verify exact signature invariance
in a deterministic small finite field before counting the model
table. The orbit bound applies to the exact integer words in the
declared fixed coefficient layout. It leaves approximate codeword
assignment, varying payload outside the named features, nonmonomial
queries, additional projections, and switched paths open.
[B077 terminal comparator](077-terminal-first-layer-table.md) · [Base-linear phase projection](../decisions/batch-045.md) · [Field switching](https://web.eecs.umich.edu/~cpeikert/pubs/ring-switching.pdf)

For the hypothetical keyless realization, use the B077 odd prime
`q = 12,007,342,276,609`, a uniform fresh coefficient mask, error
representatives in `[−19,19]`, and a ternary key of base degree
`B`. A zero-message grade supplies a base RLWE sample under the
same key, because multiplication by this secret preserves grades.
For either challenge monomial, four grades outside the two known
challenge exponent grades can be used. For any other ternary key,
its discrepancy in coefficient zero of a uniform grade mask is a
nonzero linear form over `F_q`. Conditioned on the errors, four
independent grades therefore accept a false key with probability
`(39/q)^4`. Record the enumeration size, scalar multiply-add work
and the union bound under these explicit hypotheses. This is a
modeled upper bound for the listed ternary, uniform-mask numerical
instance. It gives no security level for a different secret,
joint or switched key exposure, or a production implementation.

## Result

The finite replay checked 144 signed negacyclic monomial shifts, 16
scalar and signed permutations of a row with repeated and zero
entries, and every degree-three row over `F₅` against independent
enumeration of its full orbit. The B077 integer table has 511
orbits. The position-one binary64 oracle has 512 distinct orbits
after integer quantization. Each count requires at least 512 grades
at a power-of-two ring degree. At `N = 32768` this leaves `B ≤ 64`.
The pinned C cross-check covered eight contexts with four distinct
current tokens. The largest gate, up, normalized FFN input and FFN
output discrepancies were all below `1.383e-6` in their respective
coordinates. Exact modular counts apply to the hashed integer
records. The C check is sampled evidence for the real attention
and FFN preparation, and the all-token orbit count uses that
binary64 preparation. [Raw receipt](../../benchmarks/batch-084-grade-orbits.json)

For the numerical instance above, the four zero-message grades
come from the fresh query, before applying `W`. The mask is
independent of the error. A public unit multiplier on the error
maps its admissible set bijectively to another set of size 39.
Enumerating `3^64` secrets and checking four coefficient residuals
uses at most `4·64·3^64` modular scalar multiply-adds, about
`2^109.44` in this arithmetic count, with a false-accept union
bound below `2^-51.21`. Other enumeration overhead is outside
the multiply-add count. The bound rules out pursuing the exact
keyless ternary-base candidate at a 128-bit objective. The
coefficient sampler and projected plaintext assumptions delimit
the calculation. With a full-degree secret the phase in one grade
depends on the other mask grades through off-grade products. A
charged full-degree conversion needs its own comparison including
all keys, switching error and residency.

## Reproduction

Use the B077 integer table and the pinned B054 C capture from the
original fixtures. The Python and NumPy versions and all consumed
source and fixture hashes are recorded in the receipt. Reproduce
the numerical fingerprint on the recorded Darwin ARM64 setup.
The replay evaluates modular orbits and plaintext stage residuals.
[B077 table regeneration](077-terminal-first-layer-table.md#reproduction) · [B054 C capture](../decisions/batch-054.md#replay)

```sh
mkdir -p .check/b084
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .check/b023/python/bin/python -m experiments.stories_grade_orbit \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --b077-table .check/b077/table.i16le \
  --b054-trace .check/b054/fresh/stories260k-ffn-trace.json \
  > .check/b084/grade-orbits.json
cmp .check/b084/grade-orbits.json benchmarks/batch-084-grade-orbits.json
```

## Next discriminating test

Screen public rank separation of the actual two-private-token
position-one attention gate. For each head, let `g(u,v)` be the
RoPE-adjusted previous-minus-current logit and approximate
`sigmoid(g(u,v))` by `Σ_j L_j(u)R_j(v)`. The desired per-head value
is `V(v) + sigmoid(g(u,v))(V(u) − V(v))`. Each separated term is
the difference of `(L_j V(u))R_j` and `L_j(R_j V(v))`, supplied
by separate unary private inputs under the same public-table
allowance in both schemes. These terms can share an encrypted
product layer. Evaluate an initial cap of 128 terms per head
against a maximum `5e-4` error after the actual public W_O on
held-out token pairs. Confirm bounded approximation and signed
integer accumulator width before building an encrypted arm.
Use the same factors, optimized complex packing and the B079
quotient W2 in the CKKS control. Charge both unary lookups, the
continuation layout, evaluation keys, and both response paths.
This would test two still-hidden tokens feeding an encrypted
nonlinear successor. [CKKS quotient W2](079-output-residue-quotient.md) · [Public model equations](https://raw.githubusercontent.com/karpathy/llama2.c/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c)
