# Coefficient-extracted programmable bootstrapping for RMS

Close direct full-dimensional nearest-cell programmable bootstrapping as a candidate at the tested short-ring profiles. At degree 16,384 the complete chart permits two separate address collisions that force incompatible slopes, even after granting an arbitrary common affine encrypted correction and ideal conversion. The first tested multiplier-four profile to survive these two witnesses uses degree 32,768. Its explicit dimension-8,192 per-coordinate bank requires 4 GiB of seeded body coefficients before conversion or return. A survivor of the two-pair check still needs a complete precision and cost comparison. [Frozen protocol](coefficient-address-rms-spec.md) · [Exact receipt](../../benchmarks/coefficient-address-rms.json) · [Independent review](../reviews/batch-280-independent.md)

## Protected boundary and exact obstruction

The candidate keeps the encrypted Q1 residual. For each of the 32 independent chart coefficients at positions `256j`, sample extraction at Q0 gives a scalar LWE ciphertext directly. In `c0+c1·s`, mask element `k` at coefficient `j` is `c1[j−k]` for `k≤j` and `−c1[N+j−k]` otherwise. This is a signed permutation of all `N=8192` mask coordinates. The chart's sparse plaintext support gives no smaller direct LWE secret. The exact replay checks all coefficient positions in 16 nontrivial small-ring samples. This extraction path stays at Q0 ahead of lookup, so it avoids the high carry from ModUp before CoeffsToSlots. It still needs protected repacking, layout expansion, gamma and the residual product under the original secret. [B271 coefficient-ready producer](../batches/271-paid-scale-rms.md) · [PEGASUS, Sections III and IV](https://eprint.iacr.org/2020/1606.pdf#page=5)

Use the actual B170 polynomial `p` and gamma for feature zero. Give the evaluator a gain of the form `T(RNE(2n·m·c/q0)) + β·e` with `e=c/D`, arbitrary table entries, and arbitrary common slope `β`. All addresses lie in a single negacyclic half-turn. Within a colliding pair `e0,e1` with the same feature value `r0`, the feature's target moves by `γ·r0·(p(e1)−p(e0))`. Its allowed error at each endpoint is `5e-4`. Subtraction cancels the table and requires

```
|p(e1)−p(e0)−β(e1−e0)| ≤ 2·5e-4 / (γ·r0).
```

At the proposed smaller q0 and `n=16384,m=4` the exact words `[-906688,-906563]` and `[906563,906688]` each map to one address, `−7167` and `+7167` respectively. The pairs have the same width of 125 words. Use `r0=1.413` and `3.999` as the respective shared feature values. Both can be embedded in admissible 64-feature residuals by distributing the remaining squared energy across the other 63 coordinates. The first pair forces `β≤−2.921176262` and the second forces `β≥−2.900118853`, rounded outward. This already fails the fitted complex gate on its real component, before noise or output rounding. The same test at the successfully executed B271 high-q0 layout forces `β≤−3.002192862` and `β≥−2.870999065`. These witnesses cover the complete chart. Fitting a table specifically to the 32 pinned observations would have a narrower target. [B170 coefficient and gamma archive](../../benchmarks/batch-170-residual-rms-fixture.json) · [B268 output contract](../batches/268-live-energy-refresh-spec.md)

## Cost and disposition

| Address phase multiplier | Largest tested failing PBS degree | First PBS degree without this collision | Modeled seeded coefficients at that degree | Modeled expanded coefficients |
| ---: | ---: | ---: | ---: | ---: |
| 2 | 32,768 | 65,536 | 8 GiB | 16 GiB |
| 4 | 16,384 | 32,768 | 4 GiB | 8 GiB |

This price grants a rank-one output, one 64-bit limb, one gadget level, one GGSW control per source coordinate and ideal mask seeding. It counts two GLWE bodies per source coordinate and charges the shared bank once for all 32 queries. The per-coordinate evaluation model uses `32·8192` external products. Ternary control encodings, addresses formed by component modulus switching, protected packing, and the tests for output levels and domain all add obligations. A reduced LWE key would need a distinct key switch and reviewed transcript. The record has no security normalization, native runtime, or peak resident memory evidence. [FDFB half-domain restriction](https://eprint.iacr.org/2021/1135.pdf#page=2)

The B279 reduced modulus is a proposed geometry for this model. The native B279 intermediate chart fails even with the fold replaced by its exact reference, independently of the address obstacle. B265's eligible comparison ends with residual and energy. Its result and the B243 reusable-plan classifier timings have their original separate scopes. This probe supplies a workload-specific restriction on an established hybrid. A future smaller-address hybrid needs a qualitatively different mechanism such as bin-specific encrypted slopes, plus a paid smaller LWE key and a reproducible protected return, before another native campaign. [B265 measured boundary](../batches/265-paired-transport.md) · [B279 independent phase review](../reviews/batch-279-independent.md) · [B243 measured scope](../batches/243-fresh-client-transaction.md)

## Reproduction

Python 3.12.12 on Darwin ARM64 ran the exact check on public receipts. The two cases in the follow-up use the same test with the B271 source modulus and the documented exact scale.

```sh
python3.12 -B -m experiments.coefficient_address_rms --verify
python3.12 -B - <<'PY'
from fractions import Fraction
from experiments import coefficient_address_rms as trial
trial.Q0 = 36028797017456641
trial.K = trial.Q2 // 1024
trial.D = 7 * Fraction(2**51 * trial.K, trial.Q2)**2 * Fraction(2**19, trial.Q1)
result = trial.build()
for row in result["rows"]:
    if row["phase_multiplier"] == 4 and row["degree"] == 16384:
        print(row["witnesses"])
PY
```
