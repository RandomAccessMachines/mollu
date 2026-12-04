# Batch 288 · The 12 and 14 Chebyshev splits miss the B284 contract

Keep the current B284 basis as the control and close the five tested splits. Every (T_{12}) version misses either the Q9 endpoint or the separate top-term scale guard. The sole legal (T_{14}) schedule meets the scale target but loses its upper branch to centered lowering. Its transparent sine exceeds the F40 fitting interval, and even ideal evaluation of that inverse misses the `5e-4` gate by more than 7.70 at the public `carry=0, e=0` point. [Frozen protocol](288-even-giant-spec.md) · [Exact receipt](../../benchmarks/batch-288-even-giant.json)

## Levels, scale and work

For a term at degree (m+ell), (ell>0), use (2T_mT_ell=T_{m+ell}+T_{|m-ell|}). The checker reconstructs the original dyadic coefficients exactly. At (m=12) the degree-28 term uses (T_{16}) in B and a correction at (T_4) in A. At (m=14) that term uses (T_{14}) in B and a constant correction. Write (M=Tq_9), where (T^8=Fq_6q_7^2q_8^4). A and B must reach Q9 at scales (M) and (M/S_m), so their final sum after multiplying B by (T_m) has scale (M) before the unchanged q9 drop.

| Outer power schedule | First rejecting condition | Planned ciphertext products / relins / rescales |
| --- | --- | ---: |
| Stock cosine | B286 transparent precision | 9 / 8 / 10 |
| (T_{12}) from (T_7,T_5) | B's first baby guard and separate (T_{16}) guard | 14 / 12 / 16 |
| (T_{12}) from (T_8,T_4) | Separate (T_{16}) guard | 11 / 9 / 13 |
| (T_{12}) from even (T_6^2) | Separate (T_{16}) guard | 12 / 10 / 14 |
| (T_{14}) from (T_7^2) | B's first baby guard | 13 / 11 / 15 |
| (T_{14}) from (T_8) and even (T_6) | Transparent precision | 12 / 10 / 14 |

For (m=12), running the full degree-16 B through the stock evaluator would use five drops and end at Q8. Evaluating B through degree 14 and adding its top coefficient at Q9 requires (S_{16}<M/S_{12}) to take the strict scalar path. The three ratios violate that requirement by factors above (2^{24.27}), (2^{18.66}), and (2^{19.61}), respectively. All planned graphs reuse one Q13/P0 relinearization key and require zero cosine-stage rotations. The matching key geometry in B285 was `27,527,296 B` seeded native and `55,050,240 B` expanded coefficients. These counts price only the cosine schedule. [Stock level simulation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/polynomial/polynomial_evaluator_sim.go#L25-L32) · [B285 key and stage evidence](../../benchmarks/batch-285-scalar-trace-raw.json)

## Why the survivor failed

The legal outer power uses (T_6=2T_4T_2-T_2) and (T_{14}=2T_8T_6-T_2). In the exact transparent 64-coefficient replay the leading B drop at Q12 reaches a scale of about 5.2383 and erases its one nonzero phase word. The following upper Q11 lowering at scale 25.2768 also erases its one nonzero word. The lower Q11 branch retains seven of 63 nonzero words. Strict `MulThenAdd` guards allow this loss. Both branch replies are properly aligned at Q9 and the cosine returns at Q8. The retained Q0/Q1 geometry and output scale remain fixed throughout the screen.

The model reproduces B285's input to within `2.914e-16` on the 20 recorded slots. The alternative's three double angles yield a maximum sine magnitude of about `0.7558583`, beyond the `41/64` fit guard. Independent embedding gives sine approximately `−0.74479348576` at `carry=0, e=0`. Ideal F40 evaluation yields about `10.36793567` against (8/3). Directed complex intervals certify the failure. This result covers the public zero-mask model. The effect of encrypted noise and the realized F40 circuit remains a separate obligation.

The unchanged T12 factorization still needs its top term. Omitting it silently would change the polynomial. For the legal T14 factorization, moving B's final q10 drop after the outer product would need a q10 limb in the realized T14, which already sits at Q9. A replacement requires a joint change to the branch and outer-power scales or a newly qualified approximation. Prior work already provides direct Chebyshev long division and lazy schedules. The result here is a counterexample for these specific schedules on the fixed chart and basis. [Chen, Chillotti, and Song, §4.3](https://yongsoosong.github.io/files/papers/improved_boot.pdf#page=14) · [Lee et al., §5.2](https://opencryptology.org/2020/1549.pdf#page=17)

## Reproduction

Python 3.12.12 on Darwin ARM64 ran the exact preflight and replay on public archives. Scale decisions use rational eighth powers. The small-ring phase uses exact integer convolution and centered lowering, and the output decision uses directed intervals. Replay applies the B286 policy to descriptive binary64 fields.

```sh
PYTHONPATH="$PWD" python3.12 -B experiments/stories_b288_even_giant.py --verify
```
