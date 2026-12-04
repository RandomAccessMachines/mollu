# B331 independent review · Row-local BGV head folds

Reviewed freeze `479151c` and replay `38cfc9c`. The archived SHA-256 is `1ff71752ca0f3d526725381a62a045bf862e1aa1c62f364f535ed870b0078c0a`. An independent enumeration covers all 32×64×8 logical head terms once. In the row-local variant each row holds 16 queries and four groups of 1,024 columns. Query `q` within a row remains unchanged by the 1,024 and 2,048 head folds and by the six multiples of 16 used for the feature fold. Summing the clear slots independently recovers the per-query F40 words in both rows, with `9235562297744` and `4851845636273` for queries 0 and 16. The F24 release semantics are those of the revised B327 interface. [Frozen layout](../batches/331-row-local-heads-spec.md) · [Exact receipt](../../benchmarks/batch-331-row-local-heads.json)

I rebuilt the row-local literal V and B producers by independent modular convolution and signed sums. Both recover their intended physical lanes under the high basis. Computing the next constant coefficient as `v₀b₀−Σᵢ₌₁ᴺ⁻¹ vᵢbₙ₋ᵢ` gives `−20764495482284285370063923202555412159059331847973811541`. Its centered Q representative is `767819834840104724904601481591`. Their difference is `4671846605819 mod T`, so the high product changes the plaintext polynomial. The main replay records the high cross tensor as the first literal failure in both layouts. Both high-fold-then-drop paths pass after granting independently centered producer phases. That grant removes the actual carries and supplies no encrypted operation that would remove them.

For either layout the independent union contains eight distinct automorphisms and one relinearization key. The two head rotations and relinearization need Q1. Drop-first allows the six feature keys at Q0. High-fold-first requires all nine keys at Q1. Modeled seeded tight coefficient bytes are therefore unchanged at 1,099,776 and 2,174,976 B for the two directions. The 917,504 B compact forecast is also unchanged and uses free routing. Its 79,872 B margin against the corresponding CKKS forecast describes modeled payload for a path whose literal phase fails. Isolation of the native B330 failure and the noise, timing, and security of the revised layout remain open. [B330 native evidence](batch-330-independent.md) · [B331 summary](../batches/331-row-local-heads.md)

The independent Python 3.12.12 arithmetic passed on Darwin ARM64. The following command replays the archived exact comparison. It runs no encrypted test.

```sh
python3.12 -B -S -m experiments.stories_b331_row_local_heads --verify
```
