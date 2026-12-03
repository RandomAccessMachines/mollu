# Batch 167 · One earlier value product in the frozen P47 circuit

Frozen 2026-12-03 KST from the B154 measured native control and
the independent exact Chebyshev split. The Optimization arm uses
the isolated worktree at `8a01b7a2c47cfc06f9631755fd053e1f13a9b113`.
The two inputs to the value combination are the original public
model's separately projected and encrypted values. Preserve the
query and key preparation, 32 private token pairs and public
warmup, the 2,048-feature `5e-4` maximum error gate, and level-zero
scale `2^34` on the output. A later encrypted residual and RMS
comparison must assign both arms the same downstream level budget.

For each archived odd Chebyshev row, write `P47=L31+T32*H15`.
For each high index `32+j`, put `2*c_(32+j)` at high index `j`
and subtract `c_(32+j)` from the lower coefficient at `32−j`.
The product-to-sum identity reconstructs all eight polynomials
over the rationals represented by the archive. The exact replay
stores the two dyadic blocks and coefficient export error. Its
error bound applies to `[-1,1]` before native CKKS quantization.

Let `D` be the projected value difference. Issue both values
one level higher. Compute `D*H15` while forming `L31` and `T32`.
The final ciphertext products give `D*L31 + T32*(D*H15)`.
At gap level Q6 the high branch should reach Q2 before the
earlier value product. The low polynomial and giant reach Q1.
For output scale `s`, difference scale `s_D` and giant scale
`s_T`, request the low and high scales `s*q1/s_D` and
`s*q1*q2/(s_D*s_T)` to permit the final addition at Q1 before
one rescale. Check realized metadata and numerical values.

The proposed path saves one ciphertext-multiplication layer.
The three Q/K inputs each lose one Q limb, and the two value
inputs each acquire one. The relinearization Q8→Q7 cap and
the three prefix rotations Q7→Q6 save predicted coefficient
bytes. Run exact replay and an encrypted correctness pilot.
Only time a paired complete workload if the gate passes, with
the same trace policy, four independently drawn key blocks,
balanced order and a declared resource window. Charge additional
products, allocation, level drops and share the power basis
where valid. Hardware and production security are separate.
[B154 comparator](154-encrypted-projection-control.md) ·
[Exact split](../../benchmarks/batch-167-p47-value-split-exact.json)

## Result and handoff

The isolated worker revision is `14ac2f18e86d86f9dc86f58bf4ddd94f1ab5623b`.
The correctness pilot and the four paired blocks passed at the
unchanged output level, scale and error gate. Both arms receive
the same public fixture and shared terminal rotations within
each block. The requests are separately encrypted under the
common secret with arm-specific high-prefix keys. The maximum
occupied scalar error was `2.97803e-4` for composed and
`2.97529e-4` for weighted. The pilot also checked decoded
gap, L31, H15, the weighted high branch and T32.

| Diagnostic complete projection | Composed | Weighted split |
| --- | ---: | ---: |
| Diagnostic process CPU, marginal median | 239.7225 ms | 262.5575 ms |
| Dot, median process CPU | 74.603 ms | 61.4525 ms |
| Tail, median process CPU | 165.1805 ms | 200.677 ms |
| Ciphertext products | 15 | 21 |
| Rescales | 16 | 22 |
| Serialized key bytes | 81,795,910 | 64,493,158 |
| Serialized request bytes | 8,128,470 | 7,866,310 |
| Serialized reply bytes | 262,462 | 262,462 |

Weighted lost CPU time in all four pairs. Its paired median
CPU ratio was 1.090335. The key saving is 21.15% serialized,
and the request saving is 3.23%. Those measured byte changes
agree with the predicted one-prime geometry up to headers.
The encoded-level saving shifts the high-cap dot work down.
The split stock polynomial evaluator uses six more ciphertext
products, six more rescales and five more explicit relinearizations.
This offsets the prefix savings. Allocation volume also rises.
Keep the composed CKKS arm as the latency incumbent and the
weighted arm as a smaller-key experimental option. The explicit
shared-power schedule and the encrypted RMS successor have yet
to run. No peak memory, GPU, or security-equivalence claim follows.

The comparison used the new local exclusive lease and a 90-second
Prune hold. It remains diagnostic because the specialized test
has no bound process observer. All public preparation, key
issuance, and decryption remain outside online measurement. The
worker pilot is correctness evidence. Only the four paired
comparison blocks contribute timing. Recompute the published
counts with the exact and archived numerical replays.
[Pilot raw](../../benchmarks/batch-167-weighted-pilot-raw.json) ·
[Comparison raw](../../benchmarks/batch-167-weighted-comparison-raw.json) ·
[Independent review](../reviews/batch-167-weighted-independent.md)
