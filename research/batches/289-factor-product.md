# Batch 289 · Factoring reduces the native cosine error but misses the inverse gate

Two independently evaluated even factors reduce the maximum
transparent cosine error against the original stock cosine
from `0.01021343` to `0.00116330`. The final inverse error
drops from `88.27402` to `0.3450743` and still misses the
unchanged `5e-4` gate. This closes the frozen two-factor
implementation before fresh encryption. Both arms used the
same encoded zero-mask input, high basis and realized
relinearization key. [Frozen experiment](289-factor-product-spec.md) ·
[Native receipt](../../benchmarks/batch-289-factor-product-raw.json) ·
[Exact factor and stage replay](../../benchmarks/batch-289-factor-product-replay.json)

| Worst error over the twenty fixed points | Stock | Factored |
|---|---:|---:|
| Left factor on actual shifted input | — | 2.76912e-4 |
| Right factor on actual shifted input | — | 6.87420e-4 |
| Product after q9 rescale vs product of the decoded factors | — | 8.46738e-6 |
| Cosine vs original clear cosine of actual shifted input | 1.02134e-2 | 1.16330e-3 |
| First, second, third local angle errors | 1.036e-5 / 3.224e-6 / 1.989e-7 | 1.079e-5 / 4.908e-6 / 2.817e-7 |
| Inverse arithmetic on actual angle output | 1.89214e-1 | 2.43594e-3 |
| Final complex error against the inverse RMS target | 88.27402 | 0.3450743 |

The two exact dyadic factors have degree seven in T₂,
so their evaluator representations use the even Chebyshev
coefficients through T₁₄. The exact real unit-interval
recomposition error is at most 7.442513e-14 by the
Chebyshev l1 bound. Applied to the original B277 real chart,
the additional error through the exact F40 polynomial is
below 1e-10. Rational intervals enclose its derivative on
the complete stated real fit domain.
The factor approximation itself therefore gives a much
smaller perturbation than the observed changes. Pointwise
maxima can have different witnesses. The factor product
already sees substantial factor-local error at Q9, whereas
the last product and rescale introduce a smaller local
error in this draw. The factored sine peak is 0.65119,
above the 41/64 range of the fitted ideal inverse analysis.
No uniform numerical guarantee follows.
[Dyadic coefficient manifest](../../benchmarks/batch-289-factor-candidate.json) ·
[Ideal analysis scope](277-compact-scalar.md)

## Dependency and operation cost

The candidate's actual shared power-basis inventory is
{T₁,T₂,T₄,T₈}. The two stock degree-14 evaluations share
all these powers and consume four levels from Q13 to Q9.
Their realized scales agree with 2¹⁹ and T·q₉/2¹⁹,
where T is the stock cosine target scale. The product and
q₉ rescale give Q8 at T. Neither arm changes the three
angles, the inverse Q1 endpoint, or its 2³³ scale.
The stock trace matches the native EvalMod wrapper bit for
bit and reproduces the entire selected B285 zero-mask trace.

The actual factor-power inventory and pinned decomposition
give a pre-angle model of ten ciphertext products and
twelve Rescale calls for the factored candidate. This
counts three power products, two sets of three giant
joins and the final factor product. For stock, the
pinned model gives nine ciphertext products and ten
Rescale calls, with six non-input powers and one set of
three giant joins. Both include the terminating rescale
of each stock polynomial evaluation. These counts
exclude clear diagnostics and the duplicate stock
execution used solely for the bit comparison. The three
angles and the terminal inverse add the same operations
in each arm. The union is one actual Q13/P0 key with
27,527,296 seeded serialized bytes and 55,050,240 expanded
coefficient bytes. No latency, process residency, or
security comparison was measured.
[Pinned polynomial recursion](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial.go#L82-L149) ·
[Pinned joins and final rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/polynomial/polynomial_evaluator.go#L104-L246)

## Reproduction

The source was `fd0b331100820bf8698eb4c7dde3a7a609a6e1a4`,
Go 1.25.2 and Lattigo v6.2.0 on macOS arm64. One
cooperative CPU was reserved under
`b6aa008a-f263-4d6b-8296-277785ef8d24`. The native test
completed, recorded rejection, and issued no fresh input.
Python 3.12.12 reproduced the archived stage summaries and
exact certificates. [Native execution log](../../benchmarks/batch-289-factor-product.log)

```sh
python3.12 -B experiments/replay_b289_factor_product.py --verify

out=$(mktemp -d "${TMPDIR:-/tmp}/mollu-b289.XXXXXXXX")
python3.12 tools/research_resources.py run --owner mollu-b289 --kind verification \
  --cpu 1 --ram-mib 2600 --scratch-mib 96 --wait-seconds 20 -- \
  env GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB MOLLU_B289_SOURCE="$(git rev-parse HEAD)" \
  MOLLU_B289_RECEIPT="$out/native.json" go -C experiments/quantized test \
  -mod=readonly -p=1 -count=1 -v -run '^TestBatch289FactorProduct$'
```

The measured branch-local errors are the next diagnostic
target if pursuing a product schedule. Packing these same
inaccurate branches to save operations would not establish
accuracy. Require a stock-compatible higher-precision or
joint rounding witness before more encrypted runs.
