# Independent review of Batch 265

I inspected the native implementation at `60449bcdfe3dd95f3c4c2dc754a6fcbc2d8b5487` against the frozen [B265 protocol](../batches/265-paired-transport-spec.md), including the stronger shared-head control. I replayed the existing native pilot on Darwin ARM64 with Python 3.12.10 and exact rational arithmetic. The source and receipt hashes bind the pilot to the frozen driver, the two exact Q primes and fixed auxiliary prime, and the B219 and B170 fixtures. The executable recorded Go 1.25.2 and uses the pinned Lattigo v6.2.0 backend.

## Shared-head control

C sets both gains to scale `2^24`, leaves the differences at `2^25`, and adds the packed offset twice at `2^49`. With the folded complex contraction evaluated under one shared secret, the Q1 expression `U+iV+conj(U−iV)+2O` has ideal slots `2a+2i b`. Retagging gives `a+i b` at `2^50`; a separate stock `ScaleUpNew(...,2)` doubles the residual coefficients and scale, preserving the value and emitting Q1 `2^51`.

For the energy, writing `z=a+i b`, the sum and difference of `z` and its conjugate give `2a` and `2i b` at scale `2^50`. The code applies `X^(N/4)` by a prepared NTT/Montgomery multiplication to both ciphertext polynomials of the latter. Its square is `X^(N/2)`, which is `i` at the selected native slot roots. The two sum/difference energy operands each retag from `2^50` to `2^51`. This gives represented product `a²+i b²` at scale `2^102`, before the single relinearization and stock Q1→Q0 rescale. The 64-feature fold and chart yield exact metadata target `7·2^102/q1`. The native C code uses two offset additions and a separate exact residual scale-up. It performs no approximate division. The B264 native transform check tested the complementary monomial whose square is `−i`. All 4,096 slots of both B265 C replies independently meet the expected two-channel chart and model contract in both pilot draws. [DuetFHE, §III-A](https://arxiv.org/html/2611.29350v2#S3.SS1)

For a shared second-conjugation error `δ` in decoded units, the divided semantic product equals `a²+i b² + (a−b)δ + (1−i)δ²/4` before the local tensor relinearization, lowering and feature errors. I checked this expansion in 1,024 independent rational fixtures. The `±δ` terms share a cause. Universal primitive-noise and CKKS error bounds remain open. The one-bit encoding change, scale retags, and native precision are tested at the frozen inputs.

Source inspection gives two relinearizations and ten Galois accesses for B, three and fourteen for A, and three and twelve for C. C shares the head fold, then adds a second conjugation for the packed energy. Its general energy multiplication uses four ring products while B uses the optimized three-product square. Scalar operations, operand materialization, and Montgomery pointwise multiplication all remain inside the timed evaluator call. The counts describe the implemented paths. They are not substitutes for timing. Both controls' compact replies use separate real and imaginary query chunks. The shard arm uses ordinary real query lanes. Their protected downstream consumers are separate from the declared trusted transport comparison.

## Pilot precision and packet bytes

The first pilot archive is `d540fbce0220bd754f75a779aa2bc00b60ff0040df927e543322101cdedce087`, and its retained binary is `ec8c2989ef87a5f143d0e9835caa5437f3920a6fd9d3ddde9b2817061d3a8df8`. I recovered the exact prepared integer residual and original model join from public operands, then recomputed the maximum complex Euclidean and individual-channel errors from all 49,152 physical output samples represented by binary64 component pairs. All values are finite. Each real energy channel stays strictly in `(-1,1)`, and each complex squared error is at most `1/(2000²)`. The degree, levels, exact scales, native form, packet lengths, and singleton key-row inventory agree with the contract.

| Arm | Worst model residual | Worst model energy | Worst prepared residual | Worst prepared energy |
| --- | ---: | ---: | ---: | ---: |
| A, compact two-cut | `3.149574e-4` | `1.907616e-4` | `3.168241e-5` | `1.287037e-5` |
| B, paired shards | `3.152389e-4` | `1.971561e-4` | `2.520976e-5` | `1.389864e-5` |
| C, shared-head two-cut | `3.189834e-4` | `1.988514e-4` | `3.231172e-5` | `1.617580e-5` |

All three use five Q1 request ciphertexts and two replies, at Q1 and Q0. Exact native lengths give 1,706,258 B per request-and-reply set and 4,066,914 B including the realized ten-object union bank. Every arm shares the same selected ring, Q/P basis, and realized union within a key block. The payload comparison describes this serialization and realized bank. Separate minimal deployments and network I/O are outside the timer. Joint related-key security and uniform decoded precision remain unresolved.

## Timing and memory boundaries

The wall interval starts before the common encoding and symmetric encryption path and includes native request marshal and reopen, all server work, and native marshalling and reopening of both replies. The layout plans, public monomials, codec, evaluators, and key bank exist before the interval. Diagnostics do a second serialization and trusted decryption after the timer. The single process retains common state across the balanced key and arm orders. Charged allocations and any garbage collection during a call may reflect the preceding work, including diagnostics. The diagnostic cadence and slot counts are common across arms. The process CPU and cumulative allocation counters bracket the call just outside the wall interval. Their differences do not represent independently loaded key memory, peak live heap, or per-arm RSS. The four stage wall stamps sum to the whole operation. This comparison excludes actual network latency and a next encrypted consumer.

Each pilot retains every decoded complex value. I replayed the final two-draw pilot `74c250244e38fab94db1acc915bb74fa2d620a8059af81ea4a7488cb70078792` from source `57ff0d9b452b6f2fa077ad48575719e8ca60e0cd` with its retained confirmation binary. I verified the original-pilot parser fix and reproduced rejection when deleting one encrypted state's decoded data. Confirmation preserves each warmup's and timed sample's native gate outcome, metadata, errors and output hashes. Independent all-slot recomputation uses the pilot, while the timing archive independently validates numeric summaries and provenance. A seeded-key object's hash identifies each realized block. The same issued and expanded bank is passed to all three evaluator constructors in that block. Request layouts use fresh symmetric randomness and the fixed logical fixture. The 12 independent keys are the statistical units, with two within-key measurements per arm.

## Eligible confirmation

I independently reconstructed all 12 order rows, 36 warmups and 72 timed samples and verified the hard endpoint calculation from exact block sums. Every recorded gate passed. The timed model maxima for A, B and C were respectively `3.232713e-4 / 1.919733e-4`, `3.173414e-4 / 1.932939e-4`, and `3.257766e-4 / 1.995878e-4` for residual and energy. Each observed packet has the same native byte counts as the pilots. I reproduced rejection of a sample with an unrelated run UUID.

| Contrast | Median block ratio | IQR | Median delta for two requests | Faster blocks |
| --- | ---: | ---: | ---: | ---: |
| B/A | 0.696271 | 0.686797–0.707250 | −12.376167 ms | 12/12 |
| B/C | 0.784214 | 0.780448–0.786589 | −7.805041 ms | 12/12 |
| C/A | 0.887481 | 0.877243–0.901111 | −4.638959 ms | 12/12 |

The B/C ratio medians are 0.784843 when B runs first and 0.784214 when C runs first. B/A is 0.698640 with B first and 0.696271 with A first. These quartiles and strata describe the 12 block ratios. Median stage evaluation time was 16.690 ms in A, 10.246 ms in B, and 14.285 ms in C. Median cumulative allocated bytes per transaction are 12,046,872, 9,662,140 and 11,516,548 respectively. B used 16.10% less cumulative allocation than C, and the sample GC counts were 12, 19 and 16 in A, B and C. The candidate passed the frozen paired-median and all-block latency gates against A and C. C itself improved on A by 11.25% in the paired median.

Run `fca7d1a7-42b2-462e-bd26-7162bf22ae14` binds the clean `57ff0d9` source tree, executable `4b099a7496a88fe67f96dbd0271f8f4dcf3a4b83a0593757f43107a93024405b`, expected manifest, configuration, observer, process log and exact result bytes. I reconciled the PID and PPID to two live process observations and checked the sampled process intervals from preflight through exit. Four correctly parsed process observations span the 2.699469-second execution with a 2.101417-second maximum recorded gap and no sampled interference. The local cooperative reservation and Prune hold cover that interval. The observer supplies sampled process evidence alongside the shared reservation. The campaign SHA-256 is `4db7d16ba9acc76fd2b377898a690a4dc4b1754f9ef3e960dfbe00853ee6a81b`. [Confirmation bundle](../../benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14)

```sh
archive=benchmarks/batch-265-paired-transport/fca7d1a7-42b2-462e-bd26-7162bf22ae14
python3.12 -B -m experiments.replay_b265_paired_transport "$archive" --require-eligible
python3.12 -B -m experiments.replay_b265_paired_transport \
  --pilot benchmarks/batch-265-paired-transport-pilot.json
```

I accept the latency and allocation result for this prepared, serialized CKKS transaction, with matched key objects and two logical outputs. The existing DuetFHE square remains prior art, and the independently folded and shared-head controls remain meaningful baselines. An encrypted successor comparison must account for layout, scale or lane-wise nonlinear changes. Security, uniform complex precision and broader model cost remain open. My verification was source inspection, Python replay of both native pilots and the one eligible execution, and focused negative checks. The batch record preserves the original run commands. [Frozen protocol and reproduction](../batches/265-paired-transport.md)
