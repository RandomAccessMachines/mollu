# Batch 269 · What the periodic RMS energy can and cannot skip

Direct coefficientwise inverse RMS fails on the B265 slot-native layout. A shared coefficient-first route has a valid ideal phase and a specific opportunity to move the slot conversion before the existing square rescale. The original scale fails its strict ratio-eight coefficient window, and ideal periodicity by itself cannot remove the raised trace. Preserve the stock sparse CKKS pipeline as the incumbent until a retuned low-level producer passes native checks. [Frozen claims](269-periodic-rms-spec.md) · [Exact receipt](../../benchmarks/batch-269-periodic-rms.json)

## Exact obstruction at the current nonlinear coordinates

For any real coefficient polynomial in the cyclotomic ring, the mean of the real parts of its canonical complex slots equals its constant coefficient. The mean of the imaginary parts equals the coefficient of `X^(N/2)`. This follows by averaging over the `5^j` embeddings and their conjugates. A pointwise coefficient map replacing standard EvalMod, followed by the usual slot restoration, lets the output mean depend only on the input constant coefficient. This also holds if the map can see both constant coefficients together, since the witness holds the second one fixed. The claim allows arbitrary coordinate-specific functions after ideal periodic carry erasure.

In one 64-feature witness every residual equals `339/1024`. In the other, all features of each query equal `291/1024` or `381/1024`, alternating over queries. Both induce admissible chart energies and the same chart mean because `291²+381²=2·339²`. In the two-channel layout apply the variation in the real chunk and hold the imaginary chunk fixed. The coefficient-zero ingress is the same in both cases. For positive `t`, rationalizing the reciprocal square root gives

```
0 <= 1/t - 1/sqrt(t²+ε) <= ε/(2t³).
```

The ideal inverse-RMS means therefore differ by at least `0.08247575579563987`. The maximum inverse error on at least one witness is at least half that separation. Multiplication by the exact residual still forces normalized-residual error at least `0.011718967254165626`, since every residual has magnitude at least `291/1024`. This rejects a direct replacement on the stated residual domain under the `5e-4` gate. The archived public roster is one fixture; independently fitting a map to one clear vector would not settle the domain claim. A paid re-encoding or another nonlinear circuit remains possible. [CKKS coefficientwise refresh](https://eprint.iacr.org/2025/1403.pdf) · [Functional CKKS coefficient-input construction](https://eprint.iacr.org/2024/1623)

## A common coefficient ingress and its price

Let `Y=X^256` in dimension 8,192. Then `Y^32=-1`, and `Y^16` evaluates to `i` on the selected roots. Pack the 32 independent chart values as `Σ e_q Y^q`, with a public permutation inside each half if needed for the realized CtS orientation. For ordinary real slots define the linear transform in row `j` by summing the 32 query values against `ζ^(5^(j mod 16)·q)`, with `ζ` a primitive 64th root. The two row halves are identical. For the control's 16 complex query slots the analogous 16-column map uses `Y^16=i` to place its two channels in disjoint real coefficients. Both produce the same polynomial. The finite independent oracle tests both root orientations, both layouts, natural and within-half bit-reversed orders, and recovers all 32 coefficients at all 4,096 physical slots. This is exact model correspondence. The actual stock CtS layout and permutation still need a native test. [Pinned sparse CtS](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/ckks/dft/dft.go#L235)

Each diagonal is periodic in the input query stride, so it commutes with all feature rotations used by that arm. The diagonal map therefore commutes with the complete feature fold. Evaluate the diagonal product before the existing Q1 square rescale and keep the existing eight Q0 feature rotations after the rescale. This preserves the layer count of the square path in the ideal plan. Do not change the full-slot metadata until the feature fold creates the intended periodic signal. This motion does not commute with native rounding and switching errors. It changes their order and requires its own checked phase.

| Layout | Public diagonals | Additional Q1 rotations in one BSGS plan | Additional serialized Q1 keys if none overlap |
| --- | ---: | ---: | ---: |
| 32 ordinary real | 32 | 10 | 3,933,920 B |
| 16 packed complex | 16 | 6 | 2,360,352 B |

These are exact counts for the stated positive-offset plans and the existing one-P singleton representation. The complete refresh must use actual union costs by Galois element, compatible key lineage, representation, and cap. An ideal functional continuation starts from these coefficients, uses a sparse raised trace and CtS, evaluates a periodic approximation to `h`, and finishes in inverse-RMS slot coordinates. It can omit the final high-chain StC, at the cost of the new low-Q transform. It must also charge the final residual multiplication and the control's lane conversion or lane-wise product. One sparse EvalMod for two coefficient halves is already available in the stock setting. This candidate's distinct question is whether pushing the common coefficient chart into the producer's existing rescale can pay for the changed schedule. Functional interpolation and sparse transforms have direct precedents. [Alexandru, Kim and Polyakov](https://eprint.iacr.org/2024/1623.pdf) · [EvalRound+](https://eprint.iacr.org/2024/1379) · [PaCo](https://eprint.iacr.org/2025/886) · [Sparse CKKS transforms](https://eprint.iacr.org/2026/1023) · [DuetFHE](https://arxiv.org/html/2611.29350v2#S3.SS2)

## Exact scale gate and a public translation

B267's strict ratio-eight entry multiplies the Q0 coefficient arrays by two. Moving the original chart values themselves to the coefficients concentrates the signal. On the pinned B170 fixture, the exact lower bound on the greatest principal coordinate is `0.1714801894`, including the favorable edge of the original `5e-4` gate. It exceeds `1/8`. One fewer bit of physical energy scale gives an ideal coefficient upper bound `0.08584946971`. The approximate margin only applies before the unqualified native bridge, transformed carry and functional evaluation. If the residual entering the square has scale `2^s`, diagonals use scale `2^w`, and the chart still uses the factor-seven retag, the modeled two-prime path retains `7·2^(2s+w)/q1`. Under the strict intake and grant above it needs `2s+w ≤ 101`. Retagging the original arrays cannot produce that physical shrink. [Frozen B267 intake](../handoffs/b267-scaledown-admission-spec.md)

The place where the chart constant is added matters. Add `ε−9/64` to each squared feature before `D`, in both channels for the complex layout. The 64-feature fold incorporates that constant with no extra stage. To bound public diagonal rounding, let `m` be the ideal folded energy polynomial in the query subring and let each of the `p` diagonals have coefficient rounding error bounded by `u=2^(−w−1)`. Every output coefficient error is at most `p·u·||m||₁`. Parseval and Cauchy–Schwarz give `||m||₁≤sqrt(2 Σ_j |z_j|²)` in the periodic canonical coordinates `z`. This bounds substitution of the approximate public diagonals only. The receipt uses exact rational squared comparisons and rounds the resulting bounds upward in units of `10⁻⁹`.

| Diagonal scale | 32 real, center after `D` | 32 real, center before `D` | 16 complex, center after `D` | 16 complex, center before `D` |
| --- | ---: | ---: | ---: | ---: |
| `2^19` | 0.000306491 | 0.000081054 | 0.000153246 | 0.000040527 |
| `2^17` | 0.001225961 | 0.000324215 | 0.000612981 | 0.000162108 |

The candidate `s=41, w=19` spends one fewer energy-scale bit and has a useful conditional public-diagonal bound. The lower ingress scale may still fail to reproduce the original residual error, and the native chart, public encoder or coefficient lifts may keep the full bound out of reach. The conditional proof does not grant a runtime or uniform precision result.

## Why the high trace remains

In `Z/17[X]/(X^4+1)` use the centered arrays `c0=-8+X−8X²`, `c1=8+8X`, and secret `1+X`. The phase is zero modulo 17. Its centered lift to modulus `17·97`, followed by exact phase evaluation, gives `17X` outside the even subring. The normalized high trace, averaging `X` and `−X`, erases it. A low trace that marks only the decrypted phase as periodic supplies insufficient information about component lifts. Actual physical subring closure under the selected secret or a separate carry argument could justify a different schedule. This witness concerns ideal phases and does not claim detection rates for native samples. [B260 strand and projection evidence](260-coefficient-projection.md) · [Subring secret encapsulation](https://eprint.iacr.org/2025/1594)

The next discriminating check is a native Q1 diagonal-map/last-rescale scout using `s=41, w=19` and early centering. Restore the Q1 residual scale by integer scale-up, then check actual residual error, all 32 packed coordinates, zero-support leakage, the claimed sparse scope, and admission before issuing refresh keys. Only proceed to functional evaluation if both layouts preserve the gate and the full key/level ledger justifies it. Keep B266's ordinary BGV closure as separate evidence. [B266 exact and priced failure](266-bgv-row-pair.md)

## Reproduction

```sh
python3.12 -B -m experiments.stories_b269_periodic_rms --verify
```

Local Python 3.12.12 on Darwin ARM64 replayed the exact arithmetic and byte geometry. The receipt records the fixed B170 fixture and this batch's protocol digest. This batch has no native, Lean, security-estimator or timing run.
