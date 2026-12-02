# Batch 024 EvalMod degree at fixed wrap coverage

**Frozen 2026-12-02 from `5db1ab0`.** Batch 023 found a real scalar
residual above `0.001507` at outer wrap `-16`. The CKKS control must
either account for that wrap or justify excluding it before the lab
can use its precision as a cost baseline against alternative schemes.

Change only the declared CosDiscrete degree from 30 to 32. Keep
`N=2048`, 64 complex slots, ratio 256, `K=16`, three double angles,
both secret weights, scale, and the four-prime residual chain.
An additional generated refresh prime is counted as a cost. The
primary comparison uses exactly the same normalized scalar inputs
`m+j` for `|m|≤rho` and integer `-16≤j≤16`. Export the realized
coefficients and scales from the Lattigo path. Reuse the outward
enclosure and record lower and upper error bounds. Report the number
of primes and levels used by EvalMod. A scalar screen passes if ideal
error relative to the fractional coordinate is at most `2e-4`.
A lower witness above the threshold refutes that screen outright.

The live degree-32 run uses the three unit-domain fixtures from Batch
021, each checked through the existing complex stage gates. This
checks the profile connection. Uniform complex precision and
decryption failure probabilities require separate analysis. There
is no runtime or security-normalized comparison in this batch.

Han and Ki's CosDiscrete interpolation allocates nodes on intervals
indexed `0≤i<K` together with their negative images. Increasing
degree adds nodes within that support. The experiment tests whether
this also helps the two outer intervals in the provisional domain.
[Han and Ki, Algorithm 2](https://eprint.iacr.org/2019/688) ·
[Lattigo v6.2.0](https://github.com/tuneinsight/lattigo/blob/v6.2.0/utils/cosine/cosine_approx.go)
