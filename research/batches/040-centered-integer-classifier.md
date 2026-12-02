# Batch 040 use exact score ranges to compile a trained quadratic classifier

Frozen 2026-12-03 KST. Use the original train/test split of the
UCI Optical Recognition of Handwritten Digits dataset. Inputs
are 64 integer pixel counts in 0 through 16, indexed cyclically.
The ten public scores are

    score_c(x) = bias_c + sum_i (linear_ci x_i + edge_ci (x_i - x_(i+1))^2).

Fit the ten one-hot targets by ridge least squares on the
features x/16 and (x_i - x_(i+1))^2/256 and an unpenalized
intercept. The ridge coefficient in the normal equations is
1. Multiply the fitted scores by 4096 and round each resulting
raw-coordinate coefficient to a nearest integer, ties to even.
Freeze that integer model after training. Report test accuracy,
with ties resolved by the lowest class index. The encrypted
comparison evaluates those identical frozen scores.
[Dataset](https://doi.org/10.24432/C50P49) ·
[Polynomial encrypted inference precedent](https://proceedings.mlr.press/v48/gilad-bachrach16.html)

Compare a termwise interval bound, its per-score midpoint,
and the exact range computed by conditioning on the first
pixel. Each dynamic-programming transition adds the current
linear term and the corresponding edge weight. Close the
cycle and take the minimum and maximum across initial pixel
values. An extremizing path must give the reported score.
The exact range uses the 17-state domain and remains valid for
images absent from both datasets.

Encrypt the centered scores with a public per-class midpoint
offset; the client adds the offset back. An odd batching prime
whose centered representatives cover every certified interval
suffices for modular recovery. Compare the first eligible prime
under each bound. Exact BGV may delay the public score scaling
until decoding. Include that same option in the CKKS plan,
including a terminal product scale carried without rescaling
where the actual ciphertext modulus allows it. Use the same
prepared feature-major layout and reduction for both schemes.
Consider fewer ciphertext limbs only after sampled decryption
and explicit parameter accounting. The CKKS gate is 0.25 in
raw integer score units on retained logits. BGV must recover
them exactly. Charge all returned ciphertexts, rotations,
relinearization, client work and provisioned keys. Keep
accuracy, engineering performance and security scopes separate.
