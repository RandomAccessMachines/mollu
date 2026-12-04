# B326 clean phase gate for factored cross energy

Frozen 2026-12-04 KST against 05079675e152bb14fd3e96013588897e5dca43c0.

Use B266's frozen 32 × 64 fixture and original encrypted gain, difference, offset inputs. Its release residual remains F22 (10,12). The normalized numerator U is F24 (11,13). The low residual V is F17 with the fixed two-entry roster (5,12) and (4,13). Define H as the sum of V(U−64V) in F40. The identity is H/2^40 = sum of u²−(u−v)². The equivalent word at F41 is even by construction and never produced. This comparison grants directly forming H in F40. It assumes no decryption, reissue, division of an encrypted word by two, or client-supplied evaluated residuals.

Both widths include the endpoints. Report the all-32 difference gcd but do not use it to divide. Use the public observed minimum as a finite coding anchor and decode modulo T. The observed interval is retrospective. The first eight fixture rows are calibration, the remaining 24 form the audit split. Require strict chart inclusion and inclusive B266 transport gates for F22 release and F40 chart, and B275 normalized-model/fitted gates at all 32 rows under the complete ±3/25000 inverse perturbation. These are fixture checks.

| N | V gain/difference | T | Q0 | Q1 | P |
|---:|---|---:|---:|---:|---:|
| 4096 | 5/12 | 8898840051713 | 17592185659393 | 144115188075749377 | 40961 |
| 4096 | 4/13 | 8899605405697 | 17592185659393 | 144115188075749377 | 40961 |
| 8192 | 5/12 | 8898840051713 | 17592185438209 | 144115188075134977 | 65537 |
| 8192 | 4/13 | 8899605430273 | 17592185438209 | 144115188075134977 | 65537 |

Construct all three residuals from B266 panel inputs, multiply and fold in the exact negacyclic coefficient ring and check every physical plaintext lane. For the clean drop diagnostic grant canonical centered U and V representatives and zero masks. Use the literal U−64V coefficients and separately grant canonical recentering of this derived factor as an optimistic diagnostic. The latter grants an ideal phase unavailable without additional justification in the original encrypted contract. Compare the B266 canonical late drop followed by low feature fold against the same drop after high feature fold. Verify both quotient equations and all physical slots against exact energy words, including the intermediate before the low fold. A paid basis passes the clean screen with exact recovery at all slots; a single wrong word rejects that case. This clean model does not establish correctness or failure for every encryption and key-switch error.

If both primary schedules at the paid basis fail, enumerate increasing Q0 bit widths, keeping all other primes fixed. Try the largest compatible splitting prime at each width under a strict recurrent coefficient-payload cap against B263/B265's measured CKKS layout (1162240 / 1439744 bytes). For the competing optimistic common raw packing also report its lower CKKS payload checkpoints (719872 / 997376 bytes); passing the former cap is weaker. The modeled BGV request returns one Q1 residual and one Q0 energy after 9 / 5 Q1 input frames, for 10 / 6 total Q1 frames. Charge four feature keys at Q1 in the high-fold schedule rather than Q0. A pass only motivates further work when the unchanged ingress can actually realize the clean phase or its error budget is established. The comparison ends after these two profiles, two degrees and the bounded Q0 search. No encrypted timings.
