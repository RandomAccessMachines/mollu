# Independent review of Batch 249

I checked frozen protocol `1102725`, native source `96f1d1697990eb707319c4a0629a167b115e69d5`, and receipt SHA-256 `f031ce62c2ad473c5ff7e8e60862bb5946d79a824640f8b0d9e43b0385fae3e8`. The retained executable, B219 fixture and B170 model reference match their receipt hashes. The native fixture is B247's same 32 prepared Stories260K rows and F46 numerators. It uses a stronger output boundary. The evaluator receives the three reopened ciphertext requests and the reopened, expanded evaluation keys. It derives both ciphertext outputs before any diagnostic decryption. The trusted test owns issuance and diagnostic keys in the same process.

I enumerated the query/feature/head coordinates at every physical slot. The subset sums of the 2,048 and 4,096 shifts cover the four pairs with the same query and feature. Adding the conjugate and doubling the scale tag leaves the real residual in all four head positions at Q1 and scale `2^51`. After one relinearized square and rescale, the six shifts by `32·2^j` enumerate the 64 features of the same query. When a shift crosses a head block, those input positions are replicas in the ideal layout. The scale retag by seven and constant addition give `(sum of squares + 64ε − 9)/7` with `ε=1e-5`. Execution ends at level-zero pre-inverse energy with scale `7·2^102/Q1`.

I rebuilt all exact prepared F46 residual words and all rational energy references. The largest ideal unnormalized square sum is 11.6023299301, below the approximately 32-unit centered coefficient capacity before the final scale retag. The exact prepared chart range is `[-0.7843888193,0.3718528472]`. Its largest deviation from the B170 model chart is 0.0001846287567. I independently checked every little-endian real/imaginary pair in both native states and both draws, for 32,768 complex comparisons in total. Maximum residual model errors are `0.0003211511803` and `0.0003179483164`. Maximum energy model errors are `0.0001846908671` and `0.0001969721292`. All satisfy the 0.0005 gates against both targets. Every energy sample is strictly inside `(-1,1)`. All range and imaginary observations match the receipt.

One compatible Q1/P0 relin is used for both products. The two head rotations and conjugation each use a distinct Q1/P0 key with two singleton rows. The six feature shifts each use a distinct Q0/P0 key with one row. The Galois elements match `5^shift mod 32768` and actual conjugation element 32767. In the declared stock format each seeded row has one serialized Q/P component and expands to two. The 10-key union is 4,719,952 B of native seeded objects and 9,437,184 B of expanded coefficient arrays. The coefficient payload does not measure peak memory. I cross-checked level caps, expanded component counts and distinct serialized object hashes across the two draws.

| Endpoint objects per draw | Native serialization | Tight coefficient packing with copied header sizes |
| --- | ---: | ---: |
| Three request ciphertexts | 1,573,866 B | 1,328,106 B |
| Residual and energy exports | 787,084 B | 668,300 B |
| Seeded key union | 4,719,952 B | 3,966,288 B |
| Total on first use | 7,080,902 B | 5,962,694 B |

The tight numbers combine tested limb-level pack/unpack with modeled full-object headers. Native seeded key objects are the actual installed serialization in this test. The energy-only reply view removes 524,622 B of native residual export and preserves the computation and key union. The B247 prepared real release charges a different endpoint. B249 qualifies the sampled encrypted pre-inverse energy and residual boundary only. It does not establish a native CI outcome, certified precision, timing improvement or joint evaluation-key security.

Run `python3.12 -B .check/b249/independent.py .check/worktrees/b249-ckks-rms-energy` from the project root with the retained receipt directory. I used the existing native artifacts and did not repeat the draws.
