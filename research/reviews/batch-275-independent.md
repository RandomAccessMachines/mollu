# Batch 275 independent observed-state review

The checked specification was frozen at `ed681e7` and has SHA-256 `aaaa12839657ead06890067f8c630393948463aa919d669f714f1853fb6bb2bd`. The proposed replay has SHA-256 `516c4ac5281d530f587e4afb9a1879fcdfe69ae5352b01d4f631c4849e04e8a1`. The checked output has SHA-256 `0e4aa8b959bce1a1f7b652c033f39e8aa7b07f77e9ebdba63f6b69ea4a68a0c5`.

The interval `floor(sqrt(floor(64·2^320/(9+7e))))/2^160` to its next dyadic point encloses the exact gain. The chart checks give `9+7e≥2`. Sorting the signed product endpoints handles negative residuals and gamma coefficients. Squared-distance intervals give valid two-component complex and model component bounds, including when the same gain contributes to repeated slots. The perturbation allowance permits arbitrary real lane signs and correlations. A modeled upper bound can be conservative when lane errors are tied.

The physical feature is `slot//stride % 64` in both B268 and B275. In B the stride is 32 and a common real gain scales both components. In C the stride is 16 and the imaginary component uses the query 16 positions ahead. Gamma is the same across queries for a feature. The C formula gives four times the two lane-wise products. B268 encodes gamma at one quarter of the usual scale and then multiplies the result's scale by four after rescaling, which preserves the intended values and the common output scale. The fitted reference is the exact prepared F46 dot followed by the B170 degree-15 chart polynomial and gamma. The model reference is the pinned original B170 normalized output. The fitted complex `5e-4` and model component `2e-3` tests match the B268 source.

The independent script reconstructed all 2,048 signed F46 target words by integer arithmetic, checked their digest, parsed the arbitrary-precision chart scale separately, and used 90-digit Decimal with forward Chebyshev recurrence. All 16,384 archived complex residual slots were checked under both perturbation budgets. Every maximum lay within its exact reported enclosure and each enclosure boundary was within one `10^-12` unit of the independently calculated endpoint. Worst results across both draws were `4.88932741665043e-5` fitted complex and `6.21993851085547e-4` model component for the ideal gain. With the additional `3/25000` real gain allowance they were `9.52389884555327e-5` and `6.41717630244297e-4`, respectively. The exact upward-rounded endpoints appear in the receipt.

```sh
python3.12 -B -m experiments.replay_b275_independent
```

Executed on Darwin ARM64 with Python 3.12.12 and one cooperative CPU under lease `b9b097e2-fe54-405e-bfcc-349291d95eeb`. The independent Decimal check covers the archived trusted readouts and the stated real perturbation model. Lift, sparse coefficient-to-slot conversion, native polynomial and join rounding, operation cost, and deployment security remain separate obligations.
