# B307 planning handoff · Square of the first two classifier scores

**Next discriminating check:** branch from the real B302/B306 BGV ciphertexts at the existing Q0 output, restore the public two-column bias difference, and inspect the exact masked contrast phase before accepting a degree-eight square. Preserve all ten existing score outputs, their frame and their original correctness requirements. Light exact planning at source `7f4a112a81ea4d47614d545a3b01362f1fd08504`. Native correctness, timing and a completed batch are outside this handoff.

## Exact score contract and BGV recovery

For each fixed B301 lane use `d = original_score[0] − original_score[1]`, then `y = d²`. These two joint columns are identity coordinates after restoring their centers. Their BGV center difference is `−17648`. The CI recentered scores use a difference of `206`. Squaring the stored contrast before restoring these constants would change the target.

| B301 group | Exact inclusive margin interval |
|---|---:|
| 1,024 confirmation | [−6996, 6696] |
| 512 archived pilot | [−5814, 5536] |
| 2,560 synthetic | [−12608, 10167] |
| All 4,096 | [−12608, 10167] |

The square range is `[0,158961664]` with mean `16012248607/4096`. The prime plaintext field `T=147457` gives only roots `±d` for any realized square `r=d² mod T`, with a single root at zero. If `|d|<T/2`, the unique canonical magnitude is the smaller of the two nonnegative root representatives. Squaring that integer recovers `y`. The exhaustive half interval table has 73,729 unique square residues. The 2,808 distinct signed margins on this fixture give 2,215 different square residues, with 593 opposite-sign pairs and zero different-magnitude collisions. Directly reading the nonnegative residue as `y` fails on 2,733 lanes. Directly reading the centered residue as `y` fails on 3,050.

The bound is established on this fixed corpus. The original per-score envelope gives contrast box `[−123978,90820]`. Bounding the subtracted quadratic term-by-term over the original hidden intervals tightens it to `[−95240,59163]` and still fails to certify `|d|<T/2`. For example `−90000` and `57457` are in the relaxed box and give the same field square with different integer squares. Their reachability by this trained model remains unestablished. Any broader contract must supply a public margin bound or another loss-free representation.

An encrypted BGV output here represents the square in `F_T`. It can feed a consumer whose own contract is modulo `T`. The canonical-root conversion is an exact **trusted final decoder** on the stated image. It does not turn the ciphertext into a wider encrypted integer or preserve arbitrary higher real arithmetic. When the trusted client already receives all ten scores, integer subtraction and squaring after score release are the strongest terminal baseline and require no extra packet.

## BGV physical plan discriminator

Write `U = T·φ_s(c)` in centered integer coefficient coordinates. At a fixed level with field scale tag `σ`, restore the public constant as `center_T(σ·(c₀−c₁))` in `U` units. `T⁻¹` times this constant is added to the ciphertext body in the active ciphertext ring. The ordinary BGV tensor maps the new phase to `U²` over `Z[X]/(X^4096+1)` before ciphertext modulus reduction, with field tag `σ²`. A wrap of `Q` changes the field polynomial unless its quotient is divisible by `T`. For the actual inputs check both the component tensor recurrence and the CRT integer quotient vector `w=(U²−center_Q(U²))/Q` to separate implementation mismatch from the expected modular wrap effect. A nonzero quotient modulo `T` costs exact field correctness.

| Zero-mask transparent replay | Peak input magnitude | Peak integer-square magnitude | Off-coset wrap coefficients | Exact square slots |
|---|---:|---:|---:|---:|
| Existing second drop, then square at Q0 | 256,968 | 2,026,227,704,923 | 0 | 4,096 |
| Defer drop, square at Q1 | 5,754,082,254,975 | 977,493,363,139,875,472,439,898,902 | 4,096 | 1 |

The late q1 drop after the wrapped Q1 square retained only one exact slot. At slot zero the margin is `259`, whose expected centered square residue is `67081`, while the Q1 square produced `2058`. The unwrapped integer product decodes correctly in both rows. This isolates ciphertext-modulus reduction in the transparent model. B302's two actual masked Q0 final phase peaks across all ten outputs were around `7.43e12` and `8.23e12`. Those maxima bound the input difference but do not identify its square. A tight test uses the actual two-column difference coefficient by coefficient under the same draw, including cancellation. A sufficient zero-wrap screen is `4096·(max |U|)² < Q0/2`. When that screen is inconclusive, compute the exact negacyclic product and its quotient vector. A fresh native check should preserve the contrast and squared phase, tags, wrap vector and every slot's residue before trusted root recovery. If the contrast and exact quotient already rule out the square, stop before adding a general evaluator path.

At degree four the extra symmetric tensor has 15 polynomial products per active limb and a degree-eight result. At Q0 that is nine 4,096-coefficient polynomials, 230,400 additional tight coefficient bytes or 230,432 bytes with a separate 32-byte frame. Key issuance is unnecessary for this tensor. Charge the frame only if it is actually moved, and the coefficient storage if it remains in the worker. A live encrypted consumer still needs its declared arithmetic semantics.

## Necessary CI capacity at the realized scales

For a full real CI slot vector `y`, its ideal coefficient zero is the mean. At fixed centered modulus `Q` and declared output scale `S`, `|mean(decode)|≤floor(Q/2)/S` even after wrap. Compare with `3909240.382568359375` for the target. Square tags below use the actual 128-bit round-to-nearest-even cascade. The squared physical scale is tracked separately from that metadata round.

| Scale path using B305 m166 | Active modulus | Necessary maximum decoded mean |
|---|---:|---:|
| Square on Q0 at realized `Δ≈2.52514e13` | `288230376150876161` | `2.26016e−10` |
| Keep q1 through square with actual pre-drop `Δpre≈2.08928e20` | `2384795362072633436897281` | `2.73167e−17` |
| Drop q1 immediately after that square | `288230376150876161` | `2.73167e−17` |
| Grant Q1 at the smaller postdrop tag before squaring | `2384795362072633436897281` | `0.00187004` |

The last row is a hypothetical stronger allowance, not what deferral does. These mismatches rule out correct round-to-integer output under ordinary centered CI decoding at the specified tags. A constant output shift only changes the DC term. CI orthogonality gives `max non-DC |coefficient| ≥ sqrt(Var(y)/(2·(4096−1))) ≈ 100664.84` in decoded-value units on the same lanes. This alone excludes the same tags even with a public shift. On Q0 the unshifted mean would require a pre-square scale no larger than about `192003.30`, so an unchanged input tag and simple retagging cannot supply the missing physical scale conversion. An approximate continuation would also need a new contrast error contract. The preexisting `0.25` guarantee per score does not control the amplified square error to half a unit.

## Reproduction

```sh
python3.12 -B -S -m experiments.stories_b307_score_contrast_scout \
  | cmp - benchmarks/batch-307-score-contrast-scout.json
```

The exact replay binds the B301 and B305 raw artifact hashes and uses the
B301 integer transform helpers. A separate root calculation agreed on the
margins, canonical square-root table and ideal CI bounds. The intended
next evidence is a masked native check with the same output contract.
