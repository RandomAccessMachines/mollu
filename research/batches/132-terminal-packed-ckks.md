# Batch 132 · Terminal CKKS with 32 occupied query lanes

Frozen 2026-12-03 KST before the native run. B130 and B131
return terminal coefficient residues for a 64-feature cut.
Use the same projected-output contract to remove unused
low-Q output limbs from the B110 control. Keep archived
primes Q12 through Q20 and the native auxiliary prime. Old
Q19/Q13/Q12 become Q7/Q1/Q0. Q20 remains configured and
unused by the measured operation. Keep the tuned input scale
factor, the P47 polynomial, rounded unary values, all 16,384
output slots and the maximum complex error gate `1/2000`.

Index slots by `query + 32*feature + 2048*head`. Head fold
rotations are 2,048, 4,096 and 8,192 slots. Each of two key
blocks uses the B128 disjoint warmup, the four B130 query
pairs measured one at a time, and a 32-query packet with the
same four pairs and 28 additional distinct predetermined
checkpoint pairs. A single-query packet repeats that query
throughout its physical query lanes. Order the single runs
forward and the full packet last for block zero. Reverse
that order for block one. The full-chain fallback remains
available at the same accuracy gate if the truncated chain
fails. The shortened chain passed on the first run. The
fallback stayed unused.

Match `GOMAXPROCS=2`, `GOGC=100`, and `GOMEMLIMIT=2000MiB`
from B130 and B131. Measure slot filling, encoding and
encryption as preparation. Count online polynomial, product
and head folding plus actual serialized packet and key bytes.
Hashing and trusted decoding are outside the timers. Measure
CPU and wall time for the whole packet, with both warmups
separate. This is diagnostic terminal-cut timing. A native
encrypted successor in either scheme remains a different cut.

## Outcome

All eight single-query packets and both 32-query packets
pass. The largest complex error is `3.014094e-4`. The
single-query median is 390.460 ms process CPU. The 32-query
median is 388.426 ms per packet or 12.138 ms per query at
full occupancy. Median preparation CPU is 22.447 ms single
and 23.519 ms fully occupied. Median paired within-packet
totals for preparation and online together are 413.128 ms
and 411.944 ms respectively.

Each packet uses 5,768,250 serialized input bytes, returns
524,606 output bytes and requires 40,896,382 reusable key
bytes. It performs 14 ciphertext products, 12 relinearizations,
15 rescales and three head rotations. The output is one
degree-one Q0 ciphertext at scale `2^34`. Quantized four-field
output has a similar total return size and a larger issued
prepared input. These byte counts and CPU measurements do
not supply a matching security estimate. CKKS's ingress is
an encoded high-precision scalar gap and projected unaries.
B131 ingests a short LWE gap with client-issued weighted
gadgets and returns four exact residue vectors.
[Frozen fixtures](../../benchmarks/batch-132-terminal-packed-attention-fixture.json) ·
[Raw observations](../../benchmarks/batch-132-terminal-packed-attention-raw.json) ·
[Replay](../../benchmarks/batch-132-terminal-packed-attention-replay.json)
