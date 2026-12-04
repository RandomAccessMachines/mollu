# B334 a retained constant rejects both final fold orders

Allowing an incorrect internal tensor does not rescue the B332 three-prime path. The constant coefficient survives the high feature sum and its final Q0 quotient disagrees modulo T in all 7,543 parent-passing profiles. The lower-first order independently fails the same final test across the whole roster. B332's intermediate refusal remains unchanged. B334 adds a final-output refusal for those same prime witnesses and exact F24/F40 release contract. [Frozen protocol](334-final-projection-spec.md) · [Exact replay](../../experiments/stories_b334_final_projection.py) · [Receipt](../../benchmarks/batch-334-final-projection.json)

The row-local head fold fixes the signed Galois element 12289 modulo 16384. Its square changes the sign of the odd exponents. On the remaining even exponents the head generator changes the sign for indices congruent to two modulo four. Thus the invariant coefficient space consists of indices divisible by four. The centered drop preserves signed permutations. The six feature shifts cover 64 representatives of the head subgroup in the 256-element subgroup of residues congruent to one modulo 64. Their action is 64 times projection onto indices divisible by 256 on this invariant space. The replay checks all 2,048 invariant monomials. It retains 32 coefficients and verifies the shortcut against explicit modular folds and integer quotients with nonzero wrapping on a 32-degree example and three full-ring profiles.

For the Q1 product of the dropped V and B words, the signed constant is the ordinary constant term minus the terms that fold from index N. All rotations fix it. If its integer value is c, the high-first final lift is `D_Q1(64*c)` and the lower-first lift is `64*D_Q1(c)`. The exact quotient D_Q1 uses the stock t-scaled centered remainder, with the resulting modular scale `Q2^-2 * Q1^-1`. At Q0 the proof uses the actual centered modulus multiple modulo T. A nonzero residue at the retained constant proves that at least one final lane disagrees. The separate B332 review reconstructed this diagnosis through its independent arithmetic reference. [B332 archive](332-inter-tensor-drop.md)

| Profile | Q widths | Wrong high→drop lanes | Wrong drop→fold lanes | Modeled seeded key coefficient bytes |
|---|---|---:|---:|---:|
| Least bytes with exact parents | [44,17,34] | 8,192 | 8,192 | 1,990,656 |
| Smallest recorded B332 cross wrap | [44,29,50] | 8,192 | 8,192 | 2,396,160 |
| Largest retained Q0Q1 among exact parents | [47,50,17] | 8,192 | 8,192 | 2,608,128 |

The key forecast for the high-first order counts one compatible relinearization key and two head keys capped at Q2 plus six feature keys capped at Q1, with one P prime and singleton rows. The Q2 relinearization bank supplies its Q1 consumer through compatible reuse. These are modeled seeded coefficients without headers or measured residency. The recurrent compact byte contract is fixed independently. The replay recomputes the 32 logical F40 energies from the original factors before inspecting decoded copies. An early development diagnostic called the exact-field-lift assertion on an already-centered high representative. The final check instead compares the full modular execution and logical signed shortcut after their Q0 quotients, where their centered residues agree exactly.

Close the final-only rescue within this finite roster. It supplies no native, timing or security result and leaves other representations and prime selection rules open. Advancing a new path requires changed algebra, a different packet contract, or a separately justified public normalization. The two orders alone leave the same retained obstruction.

Reproduced on macOS 27.2.1 arm64 under a cooperative local CPU lease with Python 3.12.12. This exact fixture replay has no random draws.

```sh
python3.12 -B -S -m experiments.stories_b334_final_projection --verify
```
