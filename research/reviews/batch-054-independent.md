# Batch 054 independent review

I recomputed the full modeled-error norm and the paired
complete-time medians directly from the raw receipt. All six
arms pass their original-model and backend correspondence gates.
Each arm includes the same 256 held-out positions, with two
matched requests per independently generated key. The four
key-block orders give two blocks in each relative order for
every pair. Each ciphertext returns degree one at level zero.
[Frozen protocol](../batches/054-fresh-degree-eight-ffn.md) ·
[Raw execution](../../benchmarks/batch-054-stories-ffn-degree-eight-m1max.json)

| Real-output arm | Median complete latency | Serialized evaluation bank | Measured wire per request and reply |
| --- | ---: | ---: | ---: |
| Standard separate | 403.94 ms | 311,454,062 B | 2,360,044 B |
| Packed split | 290.45 ms | 326,135,398 B | 2,360,044 B |
| Packed factored | 238.72 ms | 255,875,702 B | 2,097,884 B |
| Packed blocked degree eight | 225.95 ms | 255,875,702 B | 2,097,884 B |
| Complex step with server real release | 227.73 ms | 246,437,750 B | 2,097,884 B |

The blocked real control is fastest. Complex step has a paired
median latency ratio of 1.010707 against it, with median ratios
1.004732, 1.007860, 1.005592 and 1.012989 by key. The two
relative-order medians are 1.007860 when the candidate runs
first and 1.011337 when it runs second. Adding preparation,
key generation, context and two measured requests gives
0.992974. Against the seven-prime factored control, the
complex-step ratio is 0.956411. It also misses the frozen 5%
target there. The terminal complex-step arm has a separate
client-extraction contract.

The real-release arms use the same seven ordered Q primes,
one P prime, and the same slot shape. The 9,437,952-byte
serialized key reduction comes from changing the
conjugation cap from five to one. The complex-step path
allocates a median 42,393,168 bytes per measured request
against 41,530,148 for blocked real. The whole-process
peak includes the campaign's simultaneous prepared material,
so it cannot identify per-arm resident memory. These are
shared-host diagnostic times.

The blocked degree-eight arm has 0.6387% aggregate and
6.6290% worst-row error. The complex real release has
0.6976% aggregate and 7.1608% worst row. Their maximum
held-out errors relative to their respective polynomial
reference are 1.44e-5 and 1.64e-4. The complete real arithmetic
comparison preserves the original output gate and shows
a key-size advantage without a latency advantage against
the strongest included control.

The blocked control has the same `N=16384`, `q0=140737488486401`,
seven-prime Q and (P=4503599627763713) as the Batch 053
factored reference. Its actual 2,097,884-byte wire result
therefore gives the same fixed-basis byte comparison for
Batch 055's exact rescaled arithmetic screen.
[Batch 055 exact-width comparison](../batches/055-degree-eight-exact-width.md)
