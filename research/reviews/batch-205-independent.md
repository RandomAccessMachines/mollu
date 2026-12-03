# Batch 205 independent review

I reviewed the scalar-factor screen frozen at `97f0aec` and replayed the exact receipt, SHA-256 `dcf450e4dce9f72b921ea667cafcc09132c8ed82285ef75f76278c4550a37ab5`, on macOS ARM64 with CPython 3.12.10. A separate rational Clenshaw expansion and exact de Casteljau subdivision reproduced all three outward Q50 bounds. [Protocol](../batches/205-broadcast-inverse-spec.md) · [Exact receipt](../../benchmarks/batch-205-broadcast-inverse.json)

```sh
set -o pipefail
uv run --offline --no-project --python 3.12.10 python -B \
  -m experiments.broadcast_inverse_screen |
  diff - benchmarks/batch-205-broadcast-inverse.json
```

The Bernstein convex-hull property bounds the unchanged head-zero polynomial on the 32 real subintervals by `5.626518044375`. For `|Re x|≤1` and `|Im x|≤1/1024`, the imaginary segment stays within modulus `1+1/1024`. Integrating the monomial derivative bound along that segment adds at most `0.022592694448`. The outward final bound is `6360333254583847/2^50`, below `5.649111` and the guard cap of 8. The exact replay also evaluates the broadcast on every stored fit and holdout energy. The active inverse and subsequent released clear arithmetic are unchanged when the intended gamma is exactly zero at inactive slots. Encoded gamma leakage, scalar shift or correction encoding, encrypted rounding and downstream error still need native evidence for this intervention. [Broadcast and enclosure](../../experiments/broadcast_inverse_screen.py)

I recomputed the fifth divided difference recursively on the six original archived head-zero energies, using the direct barycentric absolute-weight sum for normalization. The quotient exactly matches `0.0030677441119371105` to the shown digits. The six distinct nodes yield a functional that annihilates every degree-at-most-four polynomial. An ordinary single-scalar circuit with at most two sequential ciphertext multiplication layers has degree at most four, so its maximum inverse error on these six sites exceeds `5e-4`. This excludes that depth at the required intermediate inverse tolerance. It leaves downstream-only contracts, joint slot calculations and other representations open.

At degree 32,768, the four level-10 and four level-9 stored vector plaintexts contain `4(11+10)·32768·8 = 22,020,096` coefficient bytes. Scalar additions can remove those prepared operands under the proposed interface, with the same eight additions and three product levels. This is a modeled payload saving. I ran no encrypted scalar-add, memory or timing experiment. [B203 consumer context](../batches/203-consumer-rms-spec.md)
