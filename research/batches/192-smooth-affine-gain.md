# Batch 192 · Smooth correction across the B190 affine phase

Retain the quadratic gain as an alternative numerical representation. It uses the centered B190 phase directly and certifies the same frozen clear feature gate. Close the pinned extended-LUT plus directly issued packed residual profile. The coarse evaluation, residual key material and protected CKKS return still determine viability. [Frozen specification](192-smooth-affine-gain-spec.md) · [Exact receipt](../../benchmarks/batch-192-smooth-affine-gain.json)

## Continuous input and a one-value correction

For the B190 signed parameters, subtract the public half-address `2^17` from the 35-bit affine word. Since `273·480 + 32 = 2^17`, the resulting word is `U=2^18 A + 273Γ mod 2^35`. If `R=r+hq'` is the unwrapped short phase and `E` is the aggregate 16-unit public rounding error, then in turns the centered affine phase before the final wrap is

```
U/2^35 = (R+E)/(q'−1) − Γ/(4096·960·131072)  (mod 1).
```

Use `|h|≤115`, `|E|≤1840`, `|Γ|≤110400` and the B178 `2^-19`-turn input envelope. Relative to the true F40 gap this gives the exact real-gap bound `24907/125829120`. All frozen gaps and Taylor increments stay away from the half-turn boundary. The symbolic error is independent of exact high-address extraction. [B178 transport](178-module-sign-return.md) · [B190 affine word](190-affine-address.md)

Round each public coefficient of `U` to the intended dyadic full-circle lattice, using nearest even. Pass grid-aligned uint64 coefficients to the pinned native blind rotation. Its internal modulus switch is then exact on those aligned coordinates. The discarded signed residues give an **affine encrypted** real increment `δ`, with `|δ|≤115·64/S` for a lattice with `S` cells. Under the same key their sum returns the true continuous affine phase minus the coarse phase. For `g(x)=sigmoid(x)−1/2`, put `y0=g(x0)`. Three multiplication layers implement the quadratic correction

```
g(x0+δ) ≈ y0 + (1/4−y0²) δ (1−y0δ).
```

Only one coarse protected value is needed. The quadratic estimate follows from `g''/2=−g(1/4−g²)` and `|g'''|≤1/8`, giving remainder `|δ|³/48`. For the linear control, `|g''|≤1/(6√3)<1/10` gives `δ²/20`. The receipt encloses the true sigmoid using rational exponential sums and propagates the resulting independent error bands through the actual F13 weights and the archived feature references. These are clear arithmetic certificates for the frozen guarded inputs. The remaining combined gain-error budget at the qualifying quadratic grid is `1.1005378e-5` before accounting for encrypted arithmetic and the coarse return. [Derivative compensation for modulus switching](https://eprint.iacr.org/2026/1533) · [Fourier extension control](https://eprint.iacr.org/2026/367)

| Correction | Full-circle cells | Gain bound | Feature bound | Result within the clear contract |
| --- | ---: | ---: | ---: | --- |
| Quadratic | 32,768 | `2.855567e-4` | `8.665459e-4` | Explicit gain witness fails |
| Quadratic | 65,536 | `7.899463e-5` | `3.784306e-4` | Pass |
| Linear | 65,536 | `6.801030e-4` | `2.040264e-3` | Explicit gain witness fails |
| Linear | 131,072 | `2.071401e-4` | `6.332681e-4` | Explicit gain witness fails |
| Linear | 262,144 | `8.889934e-5` | `3.885239e-4` | Pass |

At 32,768 cells, repeat the raw mask word 30,720 in one coordinate of each of 229 legal binary blocks. Its coarse affine word is exactly half a cell and rounds to zero. With public body 21,253,055 this gives actual head-zero pair `(423,111)` phase 28,287,935 and an exact quadratic gain error greater than `1.288087e-4`. At 131,072 cells the linear formula's head-one `(259,421)` witness produces an error greater than `1.485535e-4`. The witnesses use valid phase tuples in the retained guards and a deterministic choice of half-cell masks. [Receipt](../../benchmarks/batch-192-smooth-affine-gain.json)

The qualifying grids also have disjoint occupied antipodes in the exact coarse-address support enclosure. An anti-periodic table can assign the exact requested coarse gain at each occupied cell and choose the opposite sign at its unused antipode. This is a finite support check across all guarded phases.

## Coarse and residual deployment

At the qualifying quadratic grid, the direct rank-three B178-style LUT bank would use `2,881,486,888` serialized bytes. The stock extended-LUT implementation keeps one `45,023,272` B bank and declares 64 chunks per lane. Its interior loop alone calls 11,157,504 external products on 256 independent inputs. The balanced linear control needs 256 such chunks. Neither figure is a measured runtime. One short BRK is reused by all lanes and both turns. [Pinned extended loop](https://github.com/sp301415/tfhe-go/blob/1aaad14d98de/tfhe/bootstrap.go) · [Extended TFHE](https://eprint.iacr.org/2023/402)

The specified CKKS residual route issues three reusable selector ciphertexts for each of eight 32-block tiles under the wide value secret. Public masked products and a rotate/add contraction accomplish the affine remainder. Reserving only the three quadratic product layers and one value layer gives a Q4 cap. Even pricing one stored polynomial per issued ciphertext at that cap, the bit bank costs `15,728,640` coefficient bytes. Measured original ingress, one stock BRK, and that selector floor total `64,685,848` B. One optimistic seeded fold rotation at Q4 and an optimistic first post-rescale relinearization at Q3 raise the partial total to `71,239,448` B. The required saving before charging the actual coarse return is `6,746,290` B. Using linear Taylor reduces the corresponding partial charge to `65,734,424` B, with a larger coarse LUT. B168's complete measured bank is `64,493,158` B. A different compressed selector representation can change the result and has its own broadcast keys and transforms. [B168 comparator](168-shared-weighted.md)

One missing primitive is a charged degree-512 rank-three torus coarse gain to degree-16,384 CKKS slots under the value key. Its switching, packing, scale and error contract all matter. The B178 field-17 destination has different semantics. Low-cap residue contraction followed by a centered coefficient lift is also insufficient on its own. For odd `q`, write `h=(q−1)/2`. In degree two, secret `1+X` and components `b=h+(1−h)X`, `a=h−X` give exact phase `q` as an integer negacyclic polynomial and phase zero at `q`. Raising the components alone carries a nonzero `q` into the wide ring. A low-cap alternative therefore owes its own normalization before the quadratic value computation.

The value product can instead consume the residue late without raising it. For encrypted value difference `V`, distribute the quadratic product as `y0V+δ(pV)−δ²(y0pV)`, where `p=1/4−y0²`. Starting `y0,V` at Q4 lets `pV` reach Q2 and `y0pV` reach Q1. A residue entering at Q2 has its square at Q1, and the final products can both reach Q0. This changes the cost of the directly issued residue selectors and fold rotation, while retaining the same real function. With one seeded residue rotation, one seeded Q3 relin and the three Q0 head rotations, its optimistic subtotal is `63,375,128` B. This leaves `1,118,030` B before the coarse return. The single modeled native Q4 seeded switch would need `3,932,160` B, making the partial sum `67,307,288` B before its other conversion costs. The alternative isolates a tighter target for a new return kernel. Scale alignment and native residual error would still need a matched encrypted test.

## Reproduction and next gate

The deterministic replay uses the Python standard library with CPython 3.12 on macOS ARM64. It reads the actual B190 selected parameters, B178 key inventory, B168 ledger and the common tracked F20/F13 inputs. Independent review byte-replayed the screen and separately checked the affine error bound, the negacyclic table's occupied antipodes, the quadratic witness and the initial seeded subtotals. A compact reusable selector atlas or a batched functional return would change the decision only if it prices its broadcast, coarse gain conversion and gain precision together. A clear Taylor improvement by itself justifies retaining the arithmetic, with the packed encrypted route held at admission.

```sh
uv run --offline --no-project --python 3.12 python -B -m experiments.smooth_affine_gain_screen |
  diff - benchmarks/batch-192-smooth-affine-gain.json
```
