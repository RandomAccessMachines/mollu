# Batch 070 single-query row folding from inherited slots

Frozen on 2026-12-03 KST at source base
`a10add3f5b217256def28cb28dea48dd3d994d9b`, before the backend or
Lean proof. Start from the same already-encrypted, real, period-64
input in both arms. The initial logical dimension is 256, with
the full physical orbit carrying repeated features. Preserve the
full-rank secret, N=16,384, seven-Q/one-P basis, E′ polynomial,
64 named output features, level zero and scale 2^34. Evaluate the
pretrained single-query Stories260K FFN. The semantic reply remains
one ciphertext and the same 64 recovered real values. This initial
comparison deliberately allows different final slot addresses and
charges the resulting client decode. A separate same-layout test
must pass before claiming encrypted reuse.
[Prior isolated result](../decisions/batch-069.md) · [Prior precision and key contract](069-fold-before-rescale.md)

Let `m=32`, `X_s=x_{s\bmod 2m}`, and use the convention
`R_k(X)_s=X_{s+k}`. A physical row is `s=mj+i`, with
`0≤i<m`. Define two public gate/up weight arrays at that slot.
Use `A_s=W_{j,i}` and `B_s=W_{j,i+m}` in even rows and
exchange them in odd rows. Compute
`V=A·X+B·R_m(X)` with two plaintext products at the product scale.
Five rotate-and-add steps at shifts 1, 2, 4, 8 and 16 produce
the sliding m-term sum. Rescale once. At exactly the row anchor
`mj`, this equals the intended complex affine value of hidden
row j. Other slots may contain adjacent-row terms. The pointwise
activation can operate on them, but the down map must read only
anchors. Padded weight rows are zero. In qualification check the
entire physical orbit against independently formed sliding-window
values and record the largest garbage magnitude.

Use the same W2 weights in the down map, split into groups of 64
hidden rows. Within a group, put both source and output at the
row-anchor stride. The diagonal keys and late real extraction are
charged at level one. Rescale and sum group contributions at level
zero. The final striped ciphertext contains the repeated 64-vector
at physical slots 0, 32, …, 2016 in each 2048-slot group and zero
elsewhere up to the CKKS error. Audit the complete physical output.
The diagonal E′ arm keeps ordinary period-64 output, with the same
number of ciphertexts and serialized coefficient words. Record the
tag and slot mapping differences in the result.

Freeze the exact anchor lemma for Lean. It models positive rotation
direction and the period before introducing error or a specific ring.

~~~lean
theorem anchor_pair_dot {R : Type*} [CommSemiring R] (m row : ℕ)
    (x w : ℕ → R) (periodic : ∀ i, x (i + 2 * m) = x i) :
    (∑ i ∈ Finset.range m,
      ((if row % 2 = 0 then w i else w (i + m)) * x (row * m + i) +
       (if row % 2 = 0 then w (i + m) else w i) * x (row * m + i + m))) =
      ∑ i ∈ Finset.range (2 * m), w i * x i
~~~

The row-packed product and sliding sum have known precedents,
including HELiKs and the packed-matrix GWAS construction. The
paired parity masks turn an already-periodic two-plane input into
one nonlinear shard with a single extra rotation. Their comparison
to the full diagonal path, and the cost of restoring ordinary
addresses, are the research questions.
[HELiKs §4](https://escholarship.org/content/qt30q2b7x0/qt30q2b7x0.pdf#page=7) · [Row-packed CKKS matrices](https://eprint.iacr.org/2019/145.pdf#page=5) · [Fhelipe layout conversions](https://people.csail.mit.edu/devadas/pubs/pldi24_fhelipe.pdf)

## Qualification and measurement

Qualify on calibration rows 0–15 and held-out rows 256–271 of the
pinned Batch 069 fixture. Keep the same 5e-4 complex maximum,
5% aggregate relative original-model error and 15% per-row maximum.
Cover the independent trusted projection and final non-anchor gates
outside the timed span. A qualification failure stops timing.
Timing uses 10 fresh key blocks, each with two disjoint held-out
rows 272–291 and separate warmups 16–25. Encrypt one ordinary input
per row outside online time and give precisely that ciphertext to
both arms. Require identical fingerprints at entry and after both
uses. Reverse order every block. Use one Go worker and GOGC=100.

Measure server latency from the encrypted input through the final
ciphertext, and separately measure online through ciphertext
serialization, decryption and extraction of 64 values. Setup,
trusted checks and creation of the common predecessor ciphertext
are outside both spans. Compare actual serialized evaluation bytes,
prepared data, allocation, grouped phase times and wire bytes.
Source, executable and process receipts bind the result. Without
cooperative reservation the campaign is diagnostic. A useful
joint gain requires at least 5% paired server improvement, favorable
medians in at least eight of ten key blocks, and at least 5% lower
serialized keys or wire with no increase in the other. Report
through-release timing independently. Charge any matching ordinary
output address costs in a separately labeled composition.
