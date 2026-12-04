# Independent review of Batch 268

The tested live refresh fails the `5e-4` added complex energy gate on both B265 producers. The traced-lift diagnostic identifies CtS as the first stage with a large discrepancy. The packed lane multiplication passes its separate small encrypted regression. All live attempts stop before an inverse RMS or residual join. [Frozen live contract](../batches/268-live-energy-refresh-spec.md) · [Producer](../batches/265-paired-transport.md) · [Independent live readout](../../experiments/review_b268_live_cts.py)

## Scope of the numerical failure

The first draw at `80b27fc` stops after both EvalMod calls return Q9. The literal reserves 13 levels, but the exported cosine's highest nonzero power is 62, with depth six. Three angle levels and an inverse of depth three give 12 executed levels, reducing Q21 to Q9. StC was provisioned at Q8. The correction at `9b81468` checks the depth and explicitly drops the surplus prime at unchanged scale. The second draw clears this stage transition and exposes the energy failure. The first receipt establishes a metadata failure. It was retained without retroactively counting an StC output.

| Second live draw | Shards | Packed control |
| --- | ---: | ---: |
| CtS principal radius | 0.097398 | 0.105933 |
| Original energy's independently reconstructed principal radius | 0.020815 | 0.043158 |
| Actual added complex error after StC | 28.26436 | 33.72450 |
| Error with ideal periodic reduction and exact slot restoration from the captured CtS | 28.26754 | 33.72586 |
| Change from replacing actual StC with exact slot restoration of actual EvalMod | 0.00655 | 0.00733 |
| Change from replacing actual EvalMod with ideal periodic reduction at exact slot restoration | 0.00102 | 0.00149 |

The replay restores the two bit-reversed coefficient halves from the 8,192 normalized CtS entries. It removes the nearest integer from each real entry and evaluates the 4,096 logical standard embeddings directly. The reference is each arm's actual input energy. The independently reconstructed later-stage differences are too small to explain the energy failure and could matter to a repaired profile at the original gate. The observed CtS radii satisfy the principal-window check while failing correspondence to the original phase. [Pinned CtS layout tests](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft_test.go#L103)

In the third draw at `40d8f4f`, ring import differs from the original energy by at most `4.25e-11` in original units. Independent replay confirms the relative traced lift changes even coefficients modulo q0 by at most `2.37e-12` and leaves odd coefficients below `2.34e-12`, both normalized by q0. The trusted traced even coefficients, with ideal CtS, periodic reduction and slot restoration, give `8.58e-10` and `9.63e-10` maximum added error. The actual CtS differs from that lift by `0.0892810` and `0.0950587` in normalized coefficient units. Starting from actual CtS with ideal subsequent stages gives `29.39849` and `30.33581`, against actual final errors `29.39921` and `30.33573`. These checks localize the observed discrepancy to CtS. Its internal cause remains open. A transparent replay of the actual rounded public diagonal matrices on the trusted lift can discriminate matrix encoding error from encrypted transform arithmetic before changing the factorization.

## Algebra, coefficients and exposure

Under the strict tag `T=2^51`, `R=8` and `k=2`, the equality `RkT=2^55` simplifies both stock scale paths. Write `q̂=2^55`, `F` for the EvalMod scale, `M=max(1,F/q̂)` for ModUp on these power-of-two scales, and `qDiv=min(1,F/q̂)`. Then `M qDiv/F=1/q̂`. CtS includes `1/(K QDiff)` with `QDiff=q0/q̂`. The normalized argument is `z/q0`, with the stock cosine shift `−1/(4K)` in Chebyshev coordinates. The ideal response multiplied by the stock StC has amplitude `RkΔE/q̂`, so the prescribed public factor `q̂/(RkΔE)` restores the original chart units. The N13→N14 embedding sends `Y` to `X²`. Sparse Trace projects onto those even coefficients. This ideal normalization binds the meaning of the actual diagnostic and supplies no native error bound. [Pinned bootstrap evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/bootstrapping/evaluator.go#L163)

The body midpoint convention of stock ModUp uses `−(q0+1)/2` at the residue `(q0−1)/2`, while the sparse mask convention uses `+(q0−1)/2`. For H32, `|z|≤(33q0−31)/2` and `|r|≤(q0−1)/2` give `|(z−r)/q0|≤16`. This bound is tight. Take `s=1+…+X^31`, `a0=(q0−1)/2`, `a[N−j]=−(q0−1)/2` for `1≤j≤31`, and `b=−as mod q0`. The phase is zero, yet the lifted constant coefficient is `16q0`. Exact rational evaluation of the shallow exported `(36,0,3)` polynomial at this integer sector exceeds 1,479 units of chart-coefficient error. This is a support witness with no occurrence probability. I independently replayed all 48 finite screens using Clenshaw evaluation. There are 12 passes, each with depth at least 11, and the slight floating differences preserve the decisions. The three-factor short Q1 family has an exact lower QP product greater than `2^442` for those depths. [Scalar evidence](../batches/268-stock-refresh-screen.md) · [Primary guide, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf#page=12)

The live draw issues the N8192→N16384 key at Q0 and the reverse key at Q1. The reverse target is the embedded N8192 secret. Reporting it as a dense N16384 target would overstate the ordinary exposure dimension. The sparse ingress has its own fixed-weight target. The dense bootstrap bank's maximum basis is approximately 1145.000003 log₂ units. Its expanded coefficient geometry is 4,461,166,592 B and the actual objects' computed binary size is 4,461,476,141 B. These values do not measure process residency, network transfers, or security. The related-secret and multi-basis assumptions remain open. [Pinned key generation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/keygenerator.go#L261) · [Sparse encapsulation](https://opencryptology.org/2022/024)

## Reproduction

I replayed the archived binary64 readouts on macOS arm64 using Python 3.12.10 and NumPy 2.3.2. The first raw SHA-256 is `6bc0415c75f95eaf03739be560f6f8188a09ab0d409330ce28ef870fc1e0dfe3`. The second is `312eeb9d9ccb48bb19c25a9d6d357c984ea8ebef9976e2e759787560f863ed6c`. The third is `5c2d868d87b729ac6c19a445158de97f024424647644236b71bbf4f002cba485`. The scalar export SHA-256 is `80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab`. The review reuses these draws. Derived numerical fields can vary with the numerical library.

```sh
python3.12 -B -m experiments.review_b268_live_cts /path/to/b268-live-raw.json
```
