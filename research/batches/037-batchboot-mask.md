# Batch 037 exercise BatchBoot's mask correction

Frozen 2026-12-03 KST. Use the published BatchBoot archive
17936945 and its default 2,048-coefficient, three-bit identity
refresh. Build its published portable FFT and SHAKE paths on
macOS ARM64. This is a correctness probe for the next packed
activation, before claiming anything about its CPU cost.

The upstream demo constructs masks with `random()` inside a
64-bit torus. At ring degree 2,048 the demo rounds those operands
to zero before blind rotation. Changing the secret or increasing
repetitions leaves that observed path unchanged. Run a paired
diagnostic with the same issued keys, clear messages, test
polynomial, and evaluator per key set. Compare these mask paths.

1. Stock demo issuance.
2. Ordinary MOSFHET SHAKE-backed 64-bit torus issuance.
3. Fresh uniform masks on the exact `2N` rotation grid with
   the body reconstructed under the same input secret and error
   distribution. This separates rounding from nonzero-mask work.

Require all 2,048 input coordinates to decode correctly. Count
nonzero rounded mask coordinates. An output mismatch is recorded
as a correctness failure of that arm. The diagnostic must never
certify a refresh based on the stock arm alone. Run at most two
key sets for this probe. Keep the upstream parameter and test
polynomial fixed. A subsequent recentering experiment constitutes
a new intervention. Inspect the first failing stage before
designing a new activation. This diagnostic does not certify the
prototype's keys, masks, or related-key transcript.
[Paper](https://www.usenix.org/conference/usenixsecurity26/presentation/li-zhihao) ·
[Published archive](https://doi.org/10.5281/zenodo.17936945)
