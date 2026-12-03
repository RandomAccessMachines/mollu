# Batch 257 · Unit scale leaves the canonical early-low BGV failure intact

Preparing for a genuine post-drop scale of one did not repair B250's early-low energy path. All three field probes granted clean, centered residual coefficients at that scale. Each wrapped 63 energy coefficients and returned the wrong residue for every query. Independent signed CRT then put all 32 energies outside the `5e-4` accuracy gate in both the single-field and split-field releases. The readouts still stayed in the prescribed `(-1,1)` chart. Keep the negative result for the priced canonical early-low representatives. [Frozen test](257-unit-drop-scale-spec.md) · [Exact receipt](../../benchmarks/batch-257-unit-drop-scale.json) · [Original B250 result](250-split-rms-energy.md)

| Plaintext field | Retained q₀ | Original scale `d^-1 mod t` | Peak unwrapped coefficient at unit scale | Wrong query residues at unit scale |
| ---: | ---: | ---: | ---: | ---: |
| 193,238,228,697,089 | 1,125,899,904,679,937 | 51,849,515,262,677 | 800,361,707,757,003,759,971,574,628,661,825 | 32 / 32 |
| 14,123,009 | 16,580,609 | 9,574,121 | 4,350,658,173,400,698,185 | 32 / 32 |
| 14,155,777 | 16,580,609 | 13,798,512 | 4,425,416,677,820,413,418 | 32 / 32 |

At field 14,123,009 and query `(259,421)`, the intended unit-scale energy residue is 1,778,942 and the centered-Q0 readout is 11,860,464. Signed CRT gives maximum model errors 1.105598 in the single-field case and 1.263868 in the split-field case. The prior-scale control independently reproduces B250's exact coefficient maxima, wrap counts and first witnesses. The quantized clear projection/residual and energy references still pass before this phase experiment.

## Native scale and operand alignment

Set `μ=d mod t` at issuance. In the native encoder use `NewScaleModT(μ,t)` for the existing gain and merged mean/skip plaintexts, and leave the difference at modular scale one. `EncodeRingT` already multiplies by the requested scale. `tensorStandard` sets the product scale to `μ·1 mod t`, and `Add` receives the offset at that same scale. `Rescale` centers and lowers every degree-two component and applies modular scale division by d. This gives `μ·d^-1=1 mod t` since the fixed primes are distinct. All later rotations and the residual square retain unit scale. The public energy offset is inserted at that square scale. The public encoding changes keep the same scalar-multiply calls, three encrypted request frames and evaluation-key dependencies. [Encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L203) · [Native tensor and scale multiplication](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L592) · [Native rescale](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go#L1363)

Leaving the pre-drop mean at scale one would invoke a scale match and change the arithmetic precondition. An alternate schedule that exports a retained high-level residual before the drop must account for its scale `μ`. B257 grants the resolved low residual at scale one. The actual quotient still subtracts `t·(ρ₀+ρ₁s+ρ₂s²)` before dividing by d. For representatives of the pre-encoded gain and offset `A_μ,M_μ`, and fresh normalized ciphertext input `U_A=A_μ+t e_A`, the pre-drop tensor with offset has normalized phase

\[
U_{AB+M}=A_{\mu}D+M_{\mu}+t(A_{\mu}e_D+D e_A+e_M)+t^2e_A e_D.
\]

The representative of the scaled signal and the linear terms change. The `t²` fresh product-error term remains. The stock `RingT2Q` uses its own residue lifts. The centered post-drop state is an explicit grant of this experiment. Actual key switching, quotient remainder and first-tensor phase headroom remain untested for the proposed issuance. [Pinned representative lift](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L376) · [Existing BGV lowering model](../../Mollu/KeylessColumns.lean)

## Independent exact probe

The head-replicated residual lies in the fixed subring `Y=X^4`, of degree 4,096. The code inverts this negacyclic embedding by a decimation-in-frequency transform and spot-checks coefficients by the direct inverse formula. The six feature folds sum all powers of the automorphism `Y↦Y^(5^32)`. A monomial with degree divisible by 64 is fixed. For a degree k with `v₂(k)=r<6`, the subgroup power `2^(5−r)` multiplies that monomial by −1, since `v₂(5^(32·2^(5−r))−1)=12−r` and `Y^4096=−1`. Its complete orbit sum vanishes. The oracle explicitly computes the surviving 64 square coefficients by signed negacyclic convolution, multiplies them by 64 and applies the affine center. Horner evaluation checks the 32 field outputs before and after centered Q0 reduction. The original-scale match checks this compressed calculation against the full-ring B250 oracle. For both scale choices the final centered CRT readout uses the emitted energy residues alone.

Reopen the ordinary early-low comparison only with an explicit low-phase construction whose dependent square and feature fold pass the same Q0 gate, or a different priced tensor schedule with an end-to-end phase argument at the unchanged release contract. The scale metadata alone supplies no such change. Concrete security and sampled full-pipeline accuracy remain separate.

The exact run used CPython 3.12.12 on macOS ARM64 under the ordinary one-CPU lease `18aaedee-a9df-401c-aa60-228556e0867f`, with protocol commit `3f9a966`. B250's receipt SHA-256 `577150b848404c9cc44b04f110ad1590f76991b27563fb86fd6441fcf67d2554` and the pinned B219/B170 fixture identities are checked on replay. [Public fixture binding](../../benchmarks/batch-257-unit-drop-scale.json) · [B249 encrypted control](249-ckks-rms-energy.md)

```sh
python3.12 -B -m experiments.stories_b257_unit_drop_scale --verify
```
