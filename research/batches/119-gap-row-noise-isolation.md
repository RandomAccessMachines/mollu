# Batch 119 · Isolate gap-gadget failures

Frozen on 2026-12-03 KST after Batch 118's archived run and
before sampling. Batch 118's two fresh controls passed all
20 probes. Both server variants failed the even-output
gate. The redundant carry failed on all 16 positive-chart
cases as well as the four wraps. Those results confound
operand magnitude, ingress error, and lookup row noise.

Use the same public roster with two fresh key draws and
a disjoint warmup at `G=17`. Compare fresh balanced `10×3`,
fresh wide `10×3`, and a server wide `10×3` gadget assembled
from three independent native GLWEs at the respective row
scales. Use this same three-row ingress for two redundant
arms. Compare original `11×3` and deeper `9×5` quotient
rotation banks on identical realized inputs, with the same
Trace and scheme-switching keys. Both banks have the same
source and target secrets and sampler distributions. A
sixth, trusted fresh redundant control issues the actual
selected `(G−1024h,h)` directly. It checks the size and
guard contract independently of server conversion.

The short LWE starts at half the former amplitude. Bias it
by `16384·2^48` before quotient selection. Its positive
chart fits `−9728 ≤ G ≤ 9728`. For the shared ordinary
cubic lookup double this ciphertext and subtract `2^52`.
This alters the realized short noise at the ordinary lookup
boundary. All six arms share it. The quotient uses the
same six lanes, packing and Trace as Batch 118. Compare
the two quotient arms on the same realized low- and high-row
source errors. Measure row residuals and the first and
final even-output gate. Use the same prepared powers two
and three throughout.

Rotate the execution position across probes and key draws.
Charge the three GLWE input serializations and issuance,
the added bank bytes, server conversion and useful product.
Recall that the field footprint includes the shared lookup
bank even if a separate deeper bank is needed for the
quotient. The measurements exclude client preparation of
the shared square and cube banks and encrypted value mixing.
Stage times remain local CPU diagnostics.

Reject a tested path if any probe misses the existing
coarse address or even-output contract. A fresh wide failure
implicates magnitude and truncation even without server
conversion. If fresh wide and independent server wide both
pass, contrast them with the original single-ciphertext
ingress. Improved accuracy with the deeper quotient bank
would implicate quotient phase error on that matched pair.
Do not pay for another wider sweep if the added work consumes
the measured budget of the packed CKKS workload before all
three powers and value mixing can be provisioned.

[Circuit bootstrapping](https://eprint.iacr.org/2024/1318) ·
[Head-first block decomposition](https://eprint.iacr.org/2024/1672)

## Outcome

All measured addresses stayed inside the corrected quotient
chart. The fresh balanced and fresh redundant controls passed
20 of 20 packets. The latter included six noncanonical carries
and reached `|D|=1535`. The fresh wide gadget and its server
counterpart from independently encrypted row scales each passed
16 of 20. Both missed the even gate at `G=9228` and `G=9728`
in both draws. This isolates a wide-operand limitation that
persists with fresh low-noise rows.

With matched redundant digits and inputs, both server versions
missed all 20 packets. The shallow and deep rotation versions
had 20,474 and 20,479 even mismatches out of 20,480 final
coefficients. Their total local medians for the ready cubic
were 258.495 and 274.310 ms, compared with 224.766 ms for
the fresh redundant control excluding client issuance. The
three scalar rows serialized to 98,352 bytes. The measured
deep bank union was 332,792,360 bytes. The two arms differ in
the depth and realized randomness of the quotient bank. The
observed failure persists with the deeper bank. Trace and
scheme switching were still charged, and this batch did not
observe the phase prior to Trace.

At `10×3`, the weighted top-row target `1024·H₀ h` is zero
modulo `2^64`. Its scheduled rotation lane and Trace supply
no useful signal. Their errors nevertheless enter the low
gadget row in this implementation. Batch 120 retains that
schedule to isolate Trace and measures this lane explicitly.
[Raw](../../benchmarks/batch-119-gap-row-isolation-raw.json) ·
[Replay](../../benchmarks/batch-119-gap-row-isolation-replay.json)
