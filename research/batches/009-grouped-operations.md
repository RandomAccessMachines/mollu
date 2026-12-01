# Batch 009 · Grouped switching in two CKKS operations

The complete-chain prototype in Batch 008 handles indexed digits at a real auxiliary basis. This batch checks its composition with two standard ciphertext operations in a small exact-format fixture. It buys no security from the earlier independent-key switch.

For a public slot rotation automorphism σ, apply σ to both components of (b,a). The input phase is then under σ(s). Switching that pair to s yields the rotated ciphertext up to the switch error. In a degree-two product (c₀,c₁,c₂), switch (c₀,c₂) from s² to s. Add the original c₁ to the resulting linear component. The result has phase c₀+c₁s+c₂s² plus switch error. These are instances of the existing affine automorphism and switch identities. Use the indexed 35+35 group assignment from Batch 008. Check output level, scale and observed complex error.

The source secrets in both compositions are deterministic functions of the destination secret. A D-RLWE hybrid that samples the source independently cannot justify the corresponding evaluation material. The test does not implement the grouped key schedule inside a bootstrapping transcript or estimate these parameters. Its goal is the first backend composition check at the same Q and P.
