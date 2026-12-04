# Independent review · Batch 292

The complete-lift result is correct for one exact deterministic scalar output. I reviewed `85e30f7fa4d7ebdd4a479b1d85a4ea78dee07163` against the specification frozen at `cb689abfacc2f693c8137467f82c3dbe7dbe308f`. The theorem concerns the information lost from a modular phase when the intended operation takes an integer quotient on its lift. [Frozen statement and model](../batches/292-repeated-drop-spec.md) · [Lean source](../../Mollu/RepeatedDrop.lean)

Let \(b=d^2\), \(k=j-i\), and \(u=(c+idM+\lfloor b/2\rfloor)\bmod b\). Splitting off the Euclidean quotient of the shifted \(i\)-th lift makes the rounded difference \(\lfloor kM/d+u/b\rfloor\). The hypotheses give \(1\le kM/d\le M-M/d\le M-1\), and \(0\le u/b<1\). This proves the exact gap and injectivity modulo \(M\) for arbitrary integer \(c\), including negative shifts. One full cycle adds \(M\) to the rounded quotient, and the consecutive cyclic gaps equal either \(\lfloor M/d\rfloor\) or \(\lceil M/d\rceil\). There are \(M\bmod d\) larger gaps when the values differ.

An exact deterministic decoder given a fixed \(c\) and a label needs at least \(d\) distinct labels to recover those \(d\) outputs. Conversely \(j=x/(dM)\) on \([0,d^2M)\) gives the required label, and Euclidean decomposition recovers \(x=c+jdM\). Thus a fixed-length sidecar for this one complete scalar class needs and suffices with \(\lceil\log_2 d\rceil\) bits. The Lean theorems establish the gap, injection and decomposition. The label count is a finite cardinality corollary. For B291, \(d=86{,}867{,}969\) gives 27 bits under this model. It is not a key-size, runtime or per-component storage estimate. [Exact finite replay](../../experiments/stories_b292_repeated_drop.py) · [B291 parameter receipt](../../benchmarks/batch-291-compact-factor.json)

## Closer boundaries

The frozen witness has \(d=17\), \(M=97\) and affine secret one. Both component pairs are centered in the original basis of modulus 1649 and have phase residue 1648. The component-rounded outputs modulo 97 are 6 and 0. A separate all-nonzero example uses `(144,144)` and `(287,1)`. Both have the same exact integer affine phase 288 and give rounded outputs 0 and 1. Even when that phase lift is given, it cannot determine this componentwise operation on the full set of inputs. The witness is scalar and makes no reachability claim for an encrypted circuit.

The next Chebyshev square would square the scale associated with the omitted \(d\)-drop, so matching the ordinary target scale requires compensation by \(d^2\) in addition to the next prime \(e\). Matching the scale alone does not recover the ordinary rounded operation. With \(R_v(x)=\lfloor(x+\lfloor v/2\rfloor)/v\rfloor\), take \(d=3,e=5\), a T2 word of 8 and pre-drop scale 9. The ordinary scalar path computes \(R_5(2R_3(8)^2-3^2)=2\). One fused quotient gives \(R_{45}(2\cdot8^2-9^2)=1\). The differing step contains a square between the drops. These are exact integer examples. Known small lifts, approximate output contracts, component access, and the composed FHE execution each require their own analysis.

## Verification

The frozen Python replay passed on Python 3.12.12 and macOS arm64. It covers 246 ordered parameter pairs, 30,289 canonical residues, and 268,709 lifts. I also recomputed the finite roster totals, independently checked the shifted floor formula for negative and wrapped input residues, and verified the cyclic gap counts and component witnesses. The Lean review was source-level. Numerical accuracy, security and performance of an encrypted execution remain open. The receipt SHA-256 is `04a941eb28aa9811afdc9459e70831118fc107c501a8ae2526b5b1806e867e54`. [Raw receipt](../../benchmarks/batch-292-repeated-drop.json)

```sh
python3.12 -B -m experiments.stories_b292_repeated_drop --verify
```
