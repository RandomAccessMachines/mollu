# Independent review of the affine half-bin profile

The exact screen changes the nominal bin from the original
signed index to twice as many bins and uses floor division
by two to find the parent B102 row. This matters for
negative inputs. Translating the cubic and removing the
higher Chebyshev terms gives the stated coefficient
corrections. The full grid uses exact fixed-point
accumulation, a matched binary64 reference and an outward
step on the rounded subtraction. It estimates the
specific finite approximation error on nominal bins.

The reviewer independently interpolated all 512 rows
using four rational samples and reproduced the table
digest and the three archived witnesses. The peak is
exactly `8359490980883 / 2^54` at query 404, key 362 and
feature 35. Trial division confirms `95,813,633` is the
first admissible splitting prime. The lightweight
`python3 -B -m experiments.stories_bin_local_affine_grid --verify`
passed. The full grid was scanned by the author. The
review checked the archived witnesses and rounding rule.
The truncation centers the even and odd terms separately.
An affine minimax claim would require a separate proof.

The planned ciphertext shape has 32 high rows and 16
periodic low positions. Each packet exposes two fewer
encrypted weighted inputs than B143. The two Q2, two Q1
and five Q0 rotation keys plus Q2 relinearization give a
smaller modeled bank. Native packet overhead stays 604 B
above paired CKKS. The figure includes native container
headers. The reviewer also replayed all 512 physical
addresses through the composed selector and fold and
counted 19 rotation actions and three encrypted products.
Encrypted accuracy, throughput and security remain open.
[Frozen construction](../batches/144-bin-local-affine-grid.md) ·
[Archived grid](../../benchmarks/batch-144-bin-local-affine-grid.json)
