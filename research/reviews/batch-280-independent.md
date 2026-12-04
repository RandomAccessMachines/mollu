# Batch 280 · Independent coefficient-address review

The frozen nearest-address screen at `8ad0289` reproduces its
receipt byte for byte. A separate exact replay converted the
B170 Chebyshev coefficients to monomials and matched the
addresses, interval endpoints and decisions for all ten rows.
The receipt SHA-256 is
`9a4c41573540ea039c8c7811edca50f4d2992d3cce15a7c1416ab40b703e9513`.
[Specification](../constructions/coefficient-address-rms-spec.md)
· [Receipt](../../benchmarks/coefficient-address-rms.json)

## Witness and applicability

The extracted mask for coefficient `j` takes mask word
`(j−k) mod N` on secret coordinate `k`, with a minus sign when
`k>j`. This is a signed permutation under the stated positive
phase convention. The subsequent integer multiply obeys
`4D<q0/2` at the frozen B279 scale `D`. No legal phase wraps
under `m=2` or `m=4`. Ties are absent because the modulus is
odd and `4nmc` cannot equal an odd multiple of `q0`. The
tested address spans lie strictly inside one negacyclic half-turn.

At `n=16384, m=4`, the low pair `[-906688,-906563]` has
address `−7167` and the high pair `[906563,906688]` has
address `7167`. Each pair has constant feature-zero magnitude
`r`. The endpoints leave nonnegative squared energy for the
other 63 features after epsilon is subtracted. Thus real
vectors can realize the four energies on the full chart.
The witness uses the pinned B170 fitted gain `p(e)` and
positive feature-zero gamma `γ=3090267/4194304`.

For a same-address pair with `e1>e0`, subtracting the fitted
feature error inequalities gives
`|β(e1−e0)−(p(e1)−p(e0))| ≤ 2/(2000 γ r)`.
The outward-rounded intervals for `β` are
`[-16.856539881,-2.921176262]` and
`[-2.900118853,2.023779321]`. They are disjoint by more than
`0.02105`. With the declared exact gain application, the
feature inequality is necessary for the complex output gate.
Constant tables are the case `β=0`.

This result constrains a single nearest-even phase address
and one slope common to both cells. Actual componentwise LWE
modulus switching can produce a different address relation.
The witnesses establish feasibility in the declared real chart.
Reachability from the finite prepared fixture or its native
fixed-point trajectory would require its own evidence.

## Direct bank cost

The smallest tested degree whose two slope intervals intersect
is `32768` at `m=4`. This gives a weak necessary-condition pass.
Under one direct Boolean-style GGSW control per original 8192
LWE coordinates, one gadget digit and rank one, each control
has two GLWE rows. At eight bytes per coefficient the two
seeded bodies cost 4 GiB across the bank. Expanding both masks
gives 8 GiB of coefficient arrays. These prices cover the
given bank geometry. They exclude seeds, headers, key
switching, ternary controls and repacking. The binary model
counts 262,144 control operations for 32 lookups. A smaller
protected source dimension or multiple encrypted subaddresses
needs a separate implementation and price.

```sh
set -o pipefail
python3.12 -B -m experiments.coefficient_address_rms --verify \
  | diff -u benchmarks/coefficient-address-rms.json -
```

This review ran exact Python arithmetic only. The result
supports rejection of the tested short direct profiles under
the frozen chart contract. Larger profiles have neither a
complete precision result nor a measured deployment result.
