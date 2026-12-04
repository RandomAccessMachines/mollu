# B333 · Cached value-Gram energy has no reuse in the pinned workload

The pinned workload has 32 distinct F13 value-difference matrices and 32 distinct Grams, even allowing independent signs on head columns. The cheapest tested use of a Gram retains a full query-dependent vector product for the skip. It exceeds the cost of squaring the residual already produced by the strong CKKS path even on a hypothetical fixed encrypted cache. Close this route on the prepared two-token workload. [Frozen screen](333-value-gram-reuse-spec.md) · [Indexed receipt](../../benchmarks/batch-333-value-gram-reuse.json)

## Exact identity and observed reuse

Write `a_q=o+s_q`, `r_q=Dg_q+a_q` and `G=DᵀD`. Expanding the squared norm gives

\[
\lVert r_q\rVert_2^2=g_q^\top Gg_q+2g_q^\top D^\top a_q+\lVert a_q\rVert_2^2
                    =g_q^\top Gg_q+a_q^\top(2r_q-a_q).
\]

The last form uses the wide residual already available for release or a successor. It needs one vector product and feature sum to handle the skip and offset. No candidate recomputes the projection. A diagonal sign matrix S on the cache columns moves `D` to `DS`, `G` to `SGS`, and `g_q` to `Sg_q`. All three energy expressions agree with the F46 prepared residual and F92 energy before epsilon on every B219/B170 row. The replay counts 32 distinct complete D matrices, 32 Gram diagonals, 32 signed-equivalence classes for each full matrix family, and 32 distinct skips and affine inputs. Each head column also has 32 signed classes. Cache eligibility in an encrypted session would come from public lineage of the same immutable block under compatible key and layout, not from comparing private values. [B219 inputs](219-small-field-receiver.md) · [B170 reference](170-projected-residual-rms.md) · [Executable check](../../experiments/stories_b333_value_gram_reuse.py)

The finite fixed-cache model checks 243 gain/skip pairs, 972 sign changes and 729 queries after an append. In its first skip witness, gain `[-1,-1]` and skip `[-1,-1,-1]` give energy 19, versus 20 when omitting the skip. For an append of columns C, the blocks `DᵀC` and `CᵀC` join the preserved `DᵀD`. At 64 features and eight existing columns, this charges 576 encrypted scalar product lanes for one additional column or 6,400 for an eight-column block. The active Gram expands and must be available for the next query. Changing one endpoint of the original two-token differences instead changes D itself. The old Gram cannot be reused on the basis of one shared token. [Exact witnesses and cost formula](../../benchmarks/batch-333-value-gram-reuse.json)

## The comparison starts after the shared projection

The baseline is the existing residual square and fold, with 64 scalar product lanes per query. For eight encrypted gains the symmetric Gram has 36 entries. Building it once for a fixed encrypted block uses 2,304 scalar product lanes within the triangular entrywise model. Each query uses 36 to form gain monomials and 36 to multiply by cached encrypted entries. The affine product adds 64, for 136 total. Even a free affine product leaves 72 versus 64, so there is no strict break-even in this model. Granting the gain monomials as well lowers online work to 36. The first strict crossover is then 83 queries on one unchanged block since `2304 + 36m < 64m`. Every observed reuse class has size one. These counts do not estimate CPU time or rule out other circuits. [B263 qualified square control](263-sharded-ckks-rms.md) · [B265 measured prepared transaction](265-paired-transport.md)

The packed B263 baseline fits all 32×64 residual terms in one degree-4,096 CKKS square. The Gram model has 1,152 pair terms in addition to the 2,048 affine terms at the final product. They need two frames at the incumbent slot capacity before routing or reductions. With the earlier monomial product this gives three online packed products in the modeled lane layout. An extra grant of one common final frame would still use two. Under conventional one-prime rescaling, the two successive products leave the same Q0 endpoint only when the query gains and cached-bank preparation reach Q2 and the cached Gram stays at Q1. This scope leaves a degree or representation conversion, any additional levels from actual gains and the error of the eventual inverse as open costs.

The favorable key union keeps the same four rotation identifiers and raises their required prefix from Q0 to Q1 for the cache preparation fold. The relinearization prefix rises from Q1 to Q2. As a coefficient price example with a hypothetical extra 53-bit limb, that square/Gram subgraph's tight seeded key payload goes from 339,968 to 903,680 bytes. One resident Q1 Gram frame adds 110,592 tight coefficient bytes for each live bank in this model. The original encrypted D is still needed for the common projection or future appends. The key calculation excludes additional packing keys. Neither the hypothetical basis nor the ingress transformations were implemented. [Max-prefix union and storage receipt](../../benchmarks/batch-333-value-gram-reuse.json)

## Prior work and disposition

Yang, Liu, and Yao shift ciphertext transformations and reusable terms of a masked attention computation offline, including the masked QK product. Orion §IV implements CKKS matrix products through staged extraction, replication and packed outer products. Both inform the cost of preparing and packing reusable encrypted data. The post-projection Gram applies the ordinary squared-norm identity. The finite evidence closes this case without establishing a new construction. Reopen this scheduling direction only for an identified repeated value block whose encrypted gains or affine costs have a separately established reuse opportunity beyond the incumbent's common-subexpression sharing. [Yang–Liu–Yao §IV](https://arxiv.org/html/2606.25349v1#S4) · [Orion §IV](https://arxiv.org/html/2512.11135v1#S4)

The byte-exact replay passed on macOS ARM64 with Python 3.12.10 under cooperative lease `0fb4fab3-51ed-4dd3-aef5-caadd4ae12e9`.

```sh
python3.12 -B -S -m experiments.stories_b333_value_gram_reuse --verify
```
