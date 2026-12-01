# Batch 015 exploratory Trace layout protocol

The reviewed start is Mollu `f84206694ab8c7b249b0f234cdc06ac77700c9f0`
and Prune FHE `0459df852a094d827ea2e63e2bbabb1211dd5552`.
Use N=32768, 128 complex slots, the checked ordered 17-prime Q chain,
P0=72057594038321153 and P1=786433. Compare exact Trace using the greedy
contiguous layout against the minimum-bound indexed layout, each with
14 full-prefix rows and the same exact-division transform schedule.

Use two independent key blocks. In each block make the low bridge and
the asymmetric aggregate return once for one fresh encryption of a
fixed public waveform from Batch 014. Fork the identical pre-Trace
ciphertext and verify its fingerprint before and after the pilot.
Generate the union of the two layouts' rows for each of the seven
rotations under the same dense and inverse-automorphed secrets.
Share identical realized rows, and sample distinct group rows separately.
The greedy pair products have integer bit lengths 71, 63 and 70.
The indexed pair products have lengths 66, 66 and 67. Both layouts have
the same modeled transform count. Time the complete seven-step Trace
because the exact multiword quotient costs may differ.

Use one warmup of each layout per key. Time two paired observations per
block with alternating leading arms, reversing the first lead in the
second block. Use two Go scheduler threads and an exclusive CPU window.
Keep generation, diagnostics and the common one-P suffix outside timed
Trace. Run that suffix and the unchanged projection on each layout's
output once per block. A qualifying output is degree one in NTT form
at level 2, scale 2^31 and 128 slots, with finite complex max error
at most 2e-4. Stop after two key blocks. The ordinary degree-256 check
is a regression fixture and does not enter the pilot data.

Select the only qualifying layout if exactly one qualifies on both draws.
If both qualify, select the faster one when its median paired time is
at least 3% lower and the sign agrees in both key blocks. In other cases
select minimum-bound indexed as the tie rule and preserve observed
variation. If neither qualifies, the primary campaign stops for
diagnosis. Freeze the selected layout and confirmation protocol before
drawing any confirmation keys. The Batch 014 14.45% result remains a
different comparison.
