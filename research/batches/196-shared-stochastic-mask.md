# Batch 196 · Keep the three masks at the smaller grid

Coefficientwise stochastic rounding preserves the
32,768-cell B195 grid with the three original B178
masks for the timed roster. Its larger error envelope
leaves only \(1.70\times10^{-6}\) in the gain budget
before protected evaluation. This enables a different
batch layout. The complete value return remains unpriced.
[Frozen contract](196-shared-stochastic-mask-spec.md) ·
[Exact receipt](../../benchmarks/batch-196-shared-stochastic-mask.json)

## Signed extraction and rounding scope

For a fixed lifted word \(a=\Delta q+r\), with
\(0\le r<\Delta\), round up from \(\Delta q\) by one
step on exactly the \(r\) coins below \(r\). The
errors are \(\Delta-r\) and \(-r\), with weighted
sum zero. If \(r>0\), the remainder of \(-a\) is
\(\Delta-r\), so replacing the coin \(u\) with
\(\Delta-1-u\) reflects the test and negates the
rounded word. Multiples of \(\Delta\) are exact.
Reducing a word modulo \(2^{35}\) leaves the
rounded value unchanged modulo that same period.
The remainder between the original and rounded
mask stays public, and its signed linear phase
supplies the correction term. Lean checks the weighted
error and sign identities. The exact replay checks
the period and the full phase arithmetic.
[Lean arithmetic](../../Mollu/SharedStochasticMask.lean) ·
[Randomized modulus switching](https://opencryptology.org/2023/910/versions/20230612T074244Z.pdf#page=8)

One coin belongs to each physical coefficient.
In an extracted phase at \(j\), distinct secret
indices use distinct mask coordinates \((j-i)\bmod1024\).
There are at most 229 selected coordinates among
the 687 indices. Conditional on the fixed input
and legal secret, their signed errors are
independent, centered and each has range width
one cell. An empty secret choice adds no term.
The body's nearest-even error contributes at most
half a cell. Hoeffding and the union bound give
\(528\exp(-15625/458)<2^{-40}\) for exceeding
63 cells at any of the 264 guarded phases. This
allows dependent lane events and uses fresh
coins for the already fixed packet. The proof
does not include upstream, bootstrap, return
or CKKS arithmetic failure.

The replay uses one rounded array for each of the
112, 112 and 32 retained phase groups and a separate
planned eight-lane warmup. It checked 21,885 scalar
cases and 2,112 synthetic phase identities, including
182,156 wrapped selected terms. This models exact
coefficient arithmetic using the pinned B178 geometry.
The encrypted implementation, joint key distribution
and receiver layout still require separate evidence.

## Numerical and cost decision

The 63-cell bound gives \(|\delta|\le63/512\) at the
32,768 grid. The existing quadratic gain and actual F13
projection yield maximum error bounds of
\(8.829817\times10^{-5}\) and
\(3.879113\times10^{-4}\), respectively, with 6,665
occupied cells and no occupied antipodes. The
16,384-cell sufficient envelope misses both numerical
gates and has 53 occupied antipodal pairs. That
control uses the quadratic and an unmodified table.

The smaller number of views removes one barrier to
coarse batching. The serial extended loop still needs
5,578,752 modeled interior external products at this
grid. Retaining B192's stock bank and modeled Q4 return
still costs 67,307,288 B against 64,493,158 B for the
complete B168 projection. No new encrypted gain or
timing result follows. [B192 comparator model](192-smooth-affine-gain.md) ·
[B168 measured projection](168-shared-weighted.md)

```sh
python3 -B -m experiments.shared_stochastic_mask |
  diff - benchmarks/batch-196-shared-stochastic-mask.json
```
