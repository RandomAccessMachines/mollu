# Batch 154 · CKKS from separate encrypted projections

Frozen 2026-12-03 KST at `535b7c973c7020fa756d3f4fee2dd8b52d602993`
before implementing the composed control. Use the pinned Stories260K
first-layer weight fixture, the 32 B132 token pairs, and its disjoint
warmup. Compare with a control that encrypts the already composed gap,
difference, and mean. Use the same downstream circuit and same realized
key set within a block to isolate the computation moved online. Record
the exact request and reply size, the loaded shared bank and the native
prefix/terminal material requirements. Run four fresh key blocks in AB,
BA, AB, BA order. Both arms run one warmup and one measured packet.
Process CPU is the primary diagnostic, with wall time, allocation churn,
and separate encoding and encryption. Use `GOMAXPROCS=2`, `GOGC=100`,
and `GOMEMLIMIT=2000MiB`. Use profiling solely for attribution.

The input consists of five separate encryptions of the RoPE-adjusted
query at position one, previous key at position zero, current key at
position one, and two projected value arrays. The public factor
`1/sqrt(8)` is in the query before quantizing all Q/K coordinates to
nearest-even F20. The operands are separately quantized and the output
uses the resulting exact signed scalar dot. This differs from B089's
rounding of the self-dot bias, so compare both arms to the same new dot
and the archived unquantized model. Values are the B132 projected F13
coordinates after the public output projection. The batch begins at
model projections and ends at the 64 pre-residual output features.
Cost of earlier projections and of a nonlinear encrypted consumer is
outside both controls.

Use standard CKKS degree 16,384 with the B137 ordered eight Q primes
and B089's existing ninth prime on the dot path. Put `q + 32*(h+8*f)`
in slot order with query lane `q`, head `h` and complex feature pair
`(f,f+32)`. Each Q/K feature index is `f mod 8`. Absorb the public
per-head B089 radius into the query encoder. Compute the key difference
under encryption, one relinearized product and one rescale to Q7,
followed by rotations 256, 512, 1024 to broadcast the normalized gap
on all 8,192 slots. For each projected value ciphertext at Q1 and scale
`2^33` form the difference and the sum at that level. Interpreting the
sum at twice its former scale represents the mean. Drop that sum to Q0
without a rescale. Compose the unchanged B089 P47 with a target scale
of `2*q1`. Its Q1 product with the difference rescales to Q0 at `2^34`.
Three rotations by 32, 64, 128 reduce heads. Release every distinct
feature only at `h=0`. Slots at `h>0` cross panels in the head fold.
Require those slots to be finite and charge the layout as a separate
output representation from B137's replicated slots.

The encrypted control must verify finite degree-one standard batched
NTT metadata and exact slots on the gap (Q7) and output (Q0). Require
at most `1e-5` complex error on the normalized gap at every slot, and
at most `1/2000` absolute error in each of the 2,048 scalar output
coordinates against the pinned model per packet. Reuse measured output
for diagnostics. Keep issuer encryption, setup, hashes, and decryption
outside the clock. Preserve failed gates in the raw record. Use key
caps Q8 relin, Q7 prefix rotations and Q0 terminal rotations. Record
the exact operation checkpoints, wire round trip and setup time.

This is a diagnostic CKKS control for comparison from real encrypted
projections. B153 starts with prepared nonlinear factors and a
different output layout. Its timings answer a different question.
Neither arm's key-security transcript is certified by this experiment.
[CKKS](https://eprint.iacr.org/2016/421) ·
[Packed matrix arithmetic](https://eprint.iacr.org/2018/1041) ·
[DuetFHE §II-B](https://arxiv.org/html/2611.29350v1#S2.SS2) ·
[Prepared control](137-complex-panel-control.md)

## Outcome

Both arms passed every warmup and timed packet under four fresh
independent key draws. The composed gap agreed at all 8,192
physical slots. Maximum normalized complex error was `1.95104e-6`
across composed packets and warmups. The maximum scalar output
error was about `2.98e-4` with a `5e-4` gate. Exact rounding
addresses remain outside the scope of the sampled bounds.

Prepared and composed median process CPU were 165.1625 ms and
241.8895 ms. The paired median ratio was 1.469548, with a median
paired difference of 77.285 ms. The three prefix rotations and
dot plus rescale account for the change. Both used the same
shared bank of 81,795,910 B. Request sizes were 2,884,666 B and
8,128,470 B, and both sent a 262,462 B reply. The native CKKS
terminal control remains the current measured budget for a
competitor that starts at separate encrypted projections.
[Raw](../../benchmarks/batch-154-projection-diagnostic-raw.json) ·
[Replay](../../benchmarks/batches-154-157-projection-ingress-replay.json)
