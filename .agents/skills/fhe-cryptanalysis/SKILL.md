---
name: fhe-cryptanalysis
description: Independently challenge the assumptions, correctness envelope, and security game of an experimental FHE construction.
---

# Fhe cryptanalysis

- Write the challenge experiment and joint distribution, including every published key, related-key message, observable policy choice, and permitted output.
- Attempt symbolic cancellation and check wraparound, correlations, finite edge cases and invalid parameter assumptions before estimating lattice costs.
- Record the exact attack scope, success probability or counterexample and what a changed distribution would require. Keep numerical estimates subordinate to the stated game.
