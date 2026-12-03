# Independent review of Batches 201 and 202

## Batch 201 · Weighted Taylor return

I reviewed the final source at `8d6a39943ea0c927bcd41f2d8f6727ed528f9b6d` and replayed receipt SHA-256 `f2f0f57172311a37918d617f97acb7e67c00f51037c63fe44ed8947a134bf836` exactly with CPython 3.12.10 on macOS ARM64. I independently rebuilt signed address sets from all 264 F40 gaps and the B196 phase and 63-cell bounds. The per-head support counts, disjoint relabeling counts and magnitude conflicts agree. Heads 0 and 2 have no disjoint three-way placement. The exact signed interval replay gives each derivative the full remaining allowance after its own Taylor weight. For heads 0 and 2 it retains respectively 1,906 and 116 full-circle relative shifts for each of the three channel pairs, exactly the disjoint choices. None combine as `d₁,d₂,d₂−d₁`. This closes the tested fixed-offset, one-extraction-per-function interface with even head-specific choices. [Protocol](../batches/201-weighted-return-spec.md) · [Receipt and source](../../benchmarks/batch-201-weighted-return.json)

The one-digit noiseless integer phase update is a multiple of `2^46` before and after signed monomial shifts. Its low bits therefore come from the public-body initialization at any fixed integer-linear readout. The ordinary rotated-step readout has constant parity because polynomial shifts of the all-ones vector are invariant modulo two. Its lattice can have a nonzero origin. I recomputed rational gain intervals at the sixteen head-zero witness cells. The largest circular residue gap is at most `0.063218` in finest F18 units, below the `0.10774862` gap needed to fit arbitrary common origin within B196's remaining separated budget. This proof covers the exact noiseless model with fixed body and readout and leaves realized encrypted row errors and adaptive public recodings open. [One-digit native boundary](batch-199-independent.md) · [Published multi-value step, Algorithm 5](https://d-nb.info/1228596468/34#page=7)

The exact clear two-code construction assigns separate high and fine shifts across 19,315 per-head occupied cells. Its maximum outward reconstruction error is `67107060/2^60`, approximately `5.821e-11`. The head-2/head-3 pair uses distinct fine offsets 5,600 and 4,320, both in chunk zero after extension. It still needs actual coefficient extraction, scale alignment, derivative outputs and a paid return. For the separate third-derivative schedule, the B178 source indexes heads by `job % 8`. Translated label differences of 3 pair heads 0 and 2 in 32 of the 128 timed pairs, so one extra pass for each uses `160×32×690 = 3,532,800` modeled external products and a 28,262,400 B ordinary one-digit seeded-body bank. These are shape and work calculations. I ran the clear replay only. [Result and pricing](../batches/201-weighted-return.md)

```sh
uv run --offline --no-project --python 3.12.10 python -B \
  -m experiments.taylor_weighted_return_screen --verify
```

## Batch 202 · Three-round inverse-root fit

I reviewed final writer `02fa3cfc5f1b30557648fe79f1da05d410f39eb8`, solver source `85c6c0a766ef6b4dd99f99b3ea740e414a798644`, and receipt SHA-256 `0aeac40353bec6a840d428ea005104276dc51022b7f8a0327d52a3b70a21ba05`. I reran checkpoint-bound verification with NumPy 2.3.5 and the pinned Stories artifact. It returned `reject`, first peak failure `holdout_b`, without a solver call. A separate rational Clenshaw evaluation reproduces the exact archived coefficient error for `(414,192)`, head 3, at energy `0.18753004186091812`. The fit gives approximately `2.3120502523326554` against `2.3092137790166243` from the archive. The difference `0.0028364733160311855` exceeds the frozen all-slot inverse gate. B177 checks that inverse at every head. Its two gamma plaintexts set non-head-zero weights to zero in the intended slot values, so the sampled clear head-zero and downstream results can pass while the frozen gate fails. The fit selection and exact divided-difference bounds give no general degree-eight rejection. The tested held-out lower witness is about `3.97e-6`, below the gate. [Protocol](../batches/202-factored-rms-spec.md) · [Recorded result](../batches/202-factored-rms.md)

The common univariate leading coefficient is `128` times the archived shared Chebyshev coefficient. Its positive eighth-root factor retags the energy scale by division. After removing original Q11 `17181442049`, the three inverse rescale rounds still divide by original `q10`, `q9`, and `q8`, leaving the inverse at Q7. Multiplying the gamma plaintext at scale `q12 q7/Δinverse` and rescaling first by original `q12`, then by `q7` after multiplication with the inverse, restores normalized scale `2^34`. This checks the modeled scale relation. Root encoding and realized noise still require a native test. I recomputed all ten changed caps, including relin, and model savings of 164,631,936 B for composed and 163,583,328 B for shared. I ran no native B202 test or timing. [Exact fit artifact](../../benchmarks/batch-202-factored-rms.json) · [B177 baseline](../batches/177-delayed-first-layer.md)

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --python 3.12 --with-requirements requirements.txt \
  python -B -m experiments.stories_b202_factored_rms \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --verify benchmarks/batch-202-factored-rms.json
```
