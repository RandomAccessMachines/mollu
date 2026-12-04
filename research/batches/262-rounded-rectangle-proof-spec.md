# Batch 262 · Signed mixed carry proof contract

Frozen on 2026-12-04 KST after the native receipt at `d433f7d`, before proving `Mollu.RoundedRectangle.centered_drop_mixed_carry`. Work over integers. Let `d>0` be the dropped modulus and let `q` be the remaining modulus. Each high lift `h_j` decomposes as `d·l_j+r_j`. Give each centered remainder the explicit bounds `1−d ≤ 2r_j ≤ d−1` and require `h10+h01 ≡ h11+h00 (mod qd)`. Prove that there is an integer `c` between −1 and 1 such that `dc=r10+r01−r11−r00`, and that `l11+l00−l10−l01 ≡ c (mod q)`.

The native independent rounding check instantiates the decomposition of each mask coefficient. The theorem concerns centered coefficient arithmetic. The size of the resulting mask span, decryption correctness, key security and the incidence of the three carry values require separate evidence. [Native rectangle](262-native-rounded-mask-spec.md) · [B262 antecedent](../handoffs/projected-mask-span.md)
