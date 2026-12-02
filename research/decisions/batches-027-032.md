# Batches 027–032 a smaller exact packed projection

The three-drop packed integer path returned the exact signed
quotients in all 8,192 lanes across four fresh draws. It shifted
two of its column rotations and its terminal row exchange to
shorter Q prefixes. It has lower serialized key storage and a
smaller input/output coefficient payload than the frozen CKKS
control. Runtime and a model-level advantage remain open.

| Batch | Intervention | Observed result |
| --- | --- | --- |
| [027](../batches/027-centered-row-lift.md) | Center the actual Q lifts of the same six row masks | Identical plaintext decodes. Three same-key, same-input pairs passed two reductions and failed the third in both arms. |
| [028](../batches/028-fixed-bfv-scale.md) | Start at the invariant fixed scale `−Q mod T` | The sum and product share one scale and need one mask per reduction. All three draws failed reduction three. |
| [029](../batches/029-unscaled-row-selector.md) | Use T=65537 and a centered selector with values zero and two | The physical mask norm fell from 32,896 to 257. The unnormalized path passed all reductions and failed all three canonical releases. |
| [030](../batches/030-short-terminal-mask.md) | Shorten the terminal mask | The row exchange and sum passed in all draws. Two of three draws failed the terminal mask. |
| [031](../batches/031-terminal-trace-projection.md) | Double the value row in the last reduction and release the quotient in both rows | All four draws returned exact duplicates through the row exchange and addition, without a terminal mask. |
| [032](../batches/032-parity-prefix-drop.md) | Apply ordinary BGV rescaling between BFV products | Both two-drop and three-drop schedules passed all four draws, including exact short-prefix mask lifts. |

The centered-representative guarantee uses the existing odd
modulus congruence. Decode equivalence requires the unreduced
integer negacyclic products to stay within the centered Q range.
The diagnostic observed a roughly 55-fold reduction in the peak
absolute scaled phase after reduction one and 2,246–3,997 fold
after reduction two. Centered phases alone do not establish a
uniform no-wrap condition. The independent review reproduced the
six field masks, paired input hashes and outcomes.
[Lean centering lemma](../../Mollu/TraceSchedule.lean) ·
[Paired phase receipt](../../benchmarks/batch-027-centered-row-lift-macos-arm64.json)

In the successful path, write `S_j=−Q_j mod T`, with j the
current level. An input scale `r*S_j` yields product scale
`r²*S_j`. Align the sum by multiplying by r, apply the short
selector, and interpret the doubled result at scale `2r²*S_j`.
An ordinary rescale preserves r while changing to the next
prefix's S. The last reduction doubles only the value row.
The exchange and addition then reveal the same quotient in both
rows, without releasing the raw score or parity sign.

| Correct path | Input levels | Release level | Rotations | Rescales | Serialized keys |
| --- | --- | ---: | ---: | ---: | ---: |
| Batch 026 CKKS | 2, 3 | 2 | 6 | 1 | 8,390,446 B |
| Full-Q packed integer | 3 | 3 | 4 | 0 | 13,109,942 B |
| Packed integer with two drops | 3 | 1 | 4 | 2 | 8,390,534 B |
| Packed integer with three drops | 3 | 0 | 4 | 3 | 7,866,134 B |

Every path performs three ciphertext products. The three-drop
arm reduces key bytes by about 6.25%. Its key set plus
input/output coefficient payload totals 8,521,494 bytes versus
9,701,166 for CKKS. This sum combines actual serialized key
counts with the calculated ciphertext coefficient payload.
It supplies no resident-memory or wall-clock result. Both arms
use matching Q/P and samplers, with distinct key schedules and
unresolved joint security. The integer paths require encrypted
parity at admission, and their repeated-output layout is a
different continuation contract from Batch 030.

[Fixed-scale failure](../../benchmarks/batch-028-fixed-scale-macos-arm64.txt) ·
[Selector diagnostics](../../benchmarks/batch-029-selector-macos-arm64.txt) ·
[Terminal mask attempts](../../benchmarks/batch-030-selector-macos-arm64.txt) ·
[Full-Q trace release](../../benchmarks/batch-031-selector-macos-arm64.txt) ·
[Actual prefix drops](../../benchmarks/batch-032-selector-macos-arm64.txt)

```sh
cd experiments/ckks
GOMAXPROCS=2 go test -p=2 -count=4 -v -run '^TestBatch0(27|31|32)'
MOLLU_BGV_SELECTOR_DIAGNOSTICS=1 GOMAXPROCS=2 go test -p=2 -count=3 -v \
  -run '^TestBatch0(28|29|30)'
```

The second command reenacts the rejected schedules and can
return a failure. The first command checks the paired phase
diagnostics and accepted execution paths. The next comparison
times the three-drop path against the same-input, one-rescale
CKKS control over the complete weighted projection.
