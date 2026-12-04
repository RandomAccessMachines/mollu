# B331 · Keeping each query in one BGV row leaves the cross-product failure

The new layout eliminates explicit row exchange while occupying all 8,192 lanes and retaining the B330 F24 release. Both layouts produce all three expected residuals in the exact zero-mask replay. Carrying the producer coefficients into the ordinary cross tensor still makes all 8,192 lanes wrong at that tensor in both layouts. This closes the layout-only intervention at the frozen basis. [Frozen comparison](331-row-local-heads-spec.md) · [Stage receipt](../../benchmarks/batch-331-row-local-heads.json)

Each 4,096-slot row now has four 1,024-slot panels. Within a panel the 16 queries in that row are interleaved across the 64 features. One aligned product uses heads 0–3 and the other uses heads 4–7. Two column folds at 1024 and 2048 sum the eight head terms before adding the role-specific offset. The six feature shifts from 16 through 512 sum each row's own queries. The replay checks all query/feature/head triples exactly once across the two products, then checks every physical copy of the F24 residual and F40 energy. It rechecks the changed F24 release and the inherited chart, fitted and model gates in clear arithmetic. [B327 changed output](327-shared-f13-difference.md) · [Exact replay](../../experiments/stories_b331_row_local_heads.py)

| First cross-path failure | Replicated queries | Row-local queries |
| --- | --- | --- |
| Literal producers, either fold order | High tensor, 8,192 lanes wrong | High tensor, 8,192 lanes wrong |
| Centered producer grant, drop then fold | Feature shift 64 | Feature shift 32 |
| Centered producer grant, fold then drop | All steps pass | All steps pass |

The literal high tensor wraps 4,095 coefficients in the old layout and 2,048 in the row-local layout. The row-local tensor's maximum unreduced coefficient is about `1.46047e57`, versus `7.38823e56` for the replicated layout. Fewer wrapped coefficients therefore do not recover the field words. The independent centered grant discards 2,048 nonzero multiples of T from each row-local producer. That leaves the same field content with different lifted coefficients for the next product. Neither layout supplies that recentering operation under encryption. [B328 literal and centered controls](328-owner-aligned-factor.md) · [Coefficient and lane witnesses](../../benchmarks/batch-331-row-local-heads.json)

B330's two native ordinary runs first disagreed at the explicit row exchange and addition after the first column fold. The corresponding old-layout zero-mask calculation passes that step here. The scale-invariant native controls first disagree at the first tensor. This experiment neither locates the source of B330's encrypted mismatch nor tests the new layout under native noise. It shows a later obstruction even when the ordinary producers and all head folds are granted ideal execution. [B330 raw draws](../../benchmarks/batch-330-native-tensor.json)

Each layout uses two head rotations per producer and six feature rotations, twelve in the chain. With direct feature rotations, both have three level-1 key families including relinearization and six level-0 families in the drop-first model. Both require nine level-1 families when folding first. The Galois identities change. The corresponding tight seeded coefficient forecasts are 1,099,776 and 2,174,976 bytes. These modeled caps are separate from the all-high native probe. Exact material dependencies appear in the receipt. The common raw packing grant counts 23,296 operand slots and three request frames. It forecasts 917,504 recurrent tight coefficient bytes for either layout versus 997,376 for equally granted CKKS. The full-panel BGV request has eleven frames and yields 2,572,288 recurrent tight bytes. These figures exclude realizing the raw packing, inter-layout consumer routing and the encrypted inverse. Neither literal arm passes the prerequisite for an encrypted comparison. [Cost and key union](../../benchmarks/batch-331-row-local-heads.json)

The exact replay passed on macOS ARM64 with Python 3.12.10 under cooperative leases `7a01c1f9-5c6b-4e4d-b4cf-66c717e66b21` and `cb0addc4-c11b-4786-875f-89bff233cba0`. It binds the B328 and B330 receipts by SHA-256. No native encrypted run, timing or security estimate was performed.

```sh
python3.12 -B -S -m experiments.stories_b331_row_local_heads --verify
```
