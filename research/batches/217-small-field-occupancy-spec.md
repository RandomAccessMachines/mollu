# Batch 217 · Spend another CRT field to keep the full query packet

Frozen 2026-12-04 KST against `a2511c61999df1979fee07245f600f4098d24e2b`.
B216's two fields failed the full-packet unit value-error box.
Try smaller, more numerous fields in the same coefficient geometry,
with a stronger error test before implementing native lookups.

Retain degree 16,384, all 32 query roots, the same ordered model
inputs and high/fine gains, F13 values, mean, Q0 and the B204/B211
guarded factored integer capacity. In the frozen catalog enumerate
primes at most 4,000 congruent to one modulo 64. For three fields
and four fields separately, take the tuple minimizing its largest
prime and then its product among those with product greater than
twice the guarded magnitude. Keep the original two fields as a
control. The query subring `Y=X^512` needs only the split of
`Y^32+1`. The ambient plaintext ring may remain partly split.

Check the nominal clean decoded residues and allowable coefficient
errors with the same centered physical input lifts. For the primary
box grant final lowering and relin error zero, allow simultaneous
independent unit errors on every gain and value phase coefficient,
and allow one unit in the high mean (none in fine). For a fixed
output coefficient `k`, each gain-error coordinate `i` pairs
with a single value-error coordinate `j=(k−i) mod N`, with sign
`epsilon=+1` for `i≤k` and `−1` otherwise. The exact decoder
argument is its clean coefficient plus `t` times the signed sum of
`D_j e_G[i] + J_i e_D[j] + t e_G[i] e_D[j]` and any mean error.
Take extrema over the four sign corners for each pair. Since the
physical words are centered in their field, the upper and lower
endpoints for positive sign are `t+|D_j+J_i|` and
`−t−|D_j−J_i|`. A negative sign flips the interval. No global
independence or probability is asserted. Reconstruct a full signed
error vector and the exact decoded residues for any rejected tuple.

Select the least field count passing the unchanged full-packet
contract. Report the possible coefficient headroom for final local
error after the primary box and the separate value-only control.
A positive outcome needs repeated processing in more fields and
must price actual RGSW passes, transport and the protected release.
Grant shared key material in cost geometry only when the same
realized secret, basis and payload dependencies permit it. Compare
against B216's four-query option and B168's paid encrypted CKKS
comparison, keeping dimensions and occupied slots visible. This
batch is an exact numerical/algebraic screen with no native speed,
security or uniform precision claim for a deployed computation.
[B211 field carrier](211-factored-noise-maps.md) ·
[B216 packing](216-query-crt-head-fold.md) ·
[B168 paid CKKS](168-shared-weighted.md)
