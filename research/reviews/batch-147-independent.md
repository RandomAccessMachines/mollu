# Independent review of the round-free affine profile

The reviewer ran the lightweight verifier and independently
reconstructed the rounded affine terms from rational
derivatives of the original cubics. All three witnesses
replay. At pair `(284,269)` and feature 20, the exact
error `12582091971687/2^54` exceeds `1/2000`. F10 slope
rounding supplies `0.000439449271738113` of that signed
error. The full-grid count of 60 failures and the global
extrema come from the original scan. No second full scan
was run. Independent trial division of the 20 eligible
NTT-congruent integers confirms the first splitting prime
above the recorded centered limit is 766,836,737.

The layout would use six lookup, seven fold, one parity
sum and five head actions, with two encrypted products.
Dropping the second Q1 weight leaves 2,623,110 native
bytes per request and reply under the unchanged limb
counts. Both are modeled costs. The fixed profile fails
before encrypted testing. A larger field can hold the
range but cannot repair the rational approximation error.
[Exact receipt](../../benchmarks/batch-147-bin-local-round-free-grid.json) ·
[Construction and reproduction](../batches/147-round-free-affine-ingress.md)
