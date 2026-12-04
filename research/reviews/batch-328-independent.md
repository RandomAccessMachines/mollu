# B328 independent review · Owner-aligned factors

Reviewed `2af2389` and replay `f10757f`. The independent N8192 F4/F13 check reconstructs both centered schedules from exact owner factors with a separate modular NTT and coefficient CRT. It agrees on both initial tensors, every feature-fold stage and both final outputs for each route. The aligned route encodes `W=64V` and computes `W(U−W)=64H`, so the low decoder must multiply by `Q1·64⁻¹ mod T`. The combined route produces its second operand using shared F13 differences and an extra gain/offset contraction. Its low decoder multiplies by `Q1`. Both tags agree with the receipt. [Frozen scope](../batches/328-owner-aligned-factor-spec.md) · [Stage evidence](../../benchmarks/batch-328-owner-aligned-factor.json) · [Independent checker](../../experiments/review_b328_owner_phase.py)

With centered parents, the aligned tensor is exact at both initial boundaries, fails in the second low fold, and fails at the final high fold. The centered combined route passes the complete high-fold-then-drop check and fails the lower-first order. The independent reviewer reconstructs the combined raw V and B producers using per-panel convolution, then the half-row and conjugation sums. They both remain exact in the high signed phase. The next product's constant term is `−295470992191515571573971817199292035478500639284349004560`. Centering at `Q0·Q1` yields `428244547751007846589224850561`. The removed part is `5299984784615 mod T` and changes the plaintext polynomial. Invertible batching makes this a direct failure witness for the raw lineage. The reviewer checked this coefficient independently. The primary replay checks every raw output lane.

At N8192 the aligned and combined compact forecasts are 1,331,200 and 1,538,048 tight bytes. Granting all gain and offset input and retaining only the two separately packed difference streams still costs 1,124,352 B against CKKS's 997,376 B under compact routing. This cost counts both output frames. It assumes the required degree, scalar streams and literal output geometry. It excludes a downstream normalized consumer, real key-switch errors, and any encrypted implementation of the clean parent lift. A gain alignment or a tag change cannot supply that lift by itself. The observation leaves practical phase, security, and speed open for other representations.

Reproduced on Darwin ARM64 with Python 3.12.12 under the project CPU allocator. No native timed experiment was run.

```sh
python3.12 -B -S -m experiments.review_b328_owner_phase
```
