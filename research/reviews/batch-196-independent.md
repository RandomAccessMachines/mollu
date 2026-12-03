# Independent review of Batch 196

I checked the frozen statement at `de3bad8`, source, and exact receipt SHA-256 `d47185e088730164a19b7e94b5c6681bfab6d5c07df0370dfe4f37c09e85941a`. The byte replay passed under CPython 3.12.10 on macOS ARM64. The receipt binds all listed source files. [Frozen protocol](../batches/196-shared-stochastic-mask-spec.md) · [Exact receipt](../../benchmarks/batch-196-shared-stochastic-mask.json)

## Signed masks and the packet bound

For `a=Δq+r` with `0≤r<Δ`, the two rounding errors `−r` and `Δ−r` have multiplicities `Δ−r` and r. Their weighted sum is zero. If `r>0`, the negative word has quotient `−q−1` and remainder `Δ−r`. The comparison `Δ−1−u<Δ−r` is equivalent to `u≥r`, so negating the selected positive rounding agrees with stochastic rounding the negative word using the reflected coin. The zero-remainder case is exact. Rounding commutes with translation by a multiple of Δ. Since Δ divides the B190 torus modulus, signed representatives and modular representatives have the same rounded torus phases.

In one extraction at position j, `i↦(j−i) mod 1024` is injective on secret indices 0 through 686. A fixed short secret selects at most 229 distinct coordinates, so the selected coin errors, with signs, stay independent within each phase. Sharing a coordinate's coin across lanes can correlate their errors. No equal dither offsets are imposed within a block. The three original masks cover 112, 112 and 32 retained packet positions, and the experiment models eight warmup phases separately. The replay checks 21,885 scalar cases and 2,112 synthetic phase identities, including 182,156 negative wrapped terms.

In cell units the centered errors have range width at most one. Nearest-even body rounding adds at most half a cell. Using Hoeffding on a 62.5-cell threshold and then taking a union over the 264 fixed logical phases bounds the 63-cell failure probability by `528 exp(−15625/458)`, which is about `8.06e−13`. The exact comparison uses `528·2^40=2^49·(33/32)`, `log 2<347/500`, and `log(33/32)<1/32`. The rational exponent exceeds that logarithmic upper bound by `71879/916000`. This is a bound over fresh rounding coins after inputs and the secret are fixed, conditional on the upstream phase guard. [Prior randomized modulus switching discussion](https://opencryptology.org/2023/910/versions/20230612T074244Z.pdf#page=8) · [B192 Taylor route](../batches/192-smooth-affine-gain.md)

## Clear gain and remaining cost

My separate exact interval replay reproduces the 32,768-cell increment `63/512`, gain bound `2844283/32212254720`, and weighted feature bound `27477885519249590879/70835497243044678205440`. The 6,665 occupied cells have zero antipodal pairs. The gain bound leaves about `1.70183e−6` for additional error once propagated to the gain output. The 16,384-cell sufficient model has 4,378 occupied cells and 53 antipodal pairs and misses the gain and feature gates. This is a sufficient-bound screen for that quadratic control.

The unchanged seeded late-residue subtotal with a modeled wide switch is 67,307,288 B against B168's complete 64,493,158 B. Keeping three physical timed masks removes the B195 view requirement in the phase model and leaves 5,578,752 modeled interior external products. The actual protected coarse return, encrypted precision, timing, and joint security remain open. The frozen wording was corrected to distinguish modeled B195 views from timed execution. [B195 layout](../batches/195-block-dither.md) · [B168 comparator](../batches/168-shared-weighted.md)

The Lean leaf `0240e718bf98a8b31553eb38370534628d986345` proves the positive-step sign reflection and the weighted scalar rounding-error identity, including the zero remainder. I audited its statement and proof source. The proof worker reported the kernel, axiom, and independent checker passes. Those scalar statements leave the implemented decomposition, independence, probability, and precision comparisons to the separate evidence. [Lean source](../../Mollu/SharedStochasticMask.lean)

```sh
uv run --offline --no-project --python 3.12.10 python -B -m experiments.shared_stochastic_mask | diff - benchmarks/batch-196-shared-stochastic-mask.json
```
