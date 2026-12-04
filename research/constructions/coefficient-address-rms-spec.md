# Frozen coefficient-address RMS hybrid probe

Frozen 2026-12-04 KST at base `20fe745a9dc7aecef3316a24575b5fb3c6c2d241`.
Test one protected hybrid from B279's proposed coefficient-ready Q0
state. Extract the 32 coefficient phases at indices `256j`, `j=0,…,31`,
as LWE. Keep the actual Q1 encrypted residual. Evaluate one ordinary
nearest-cell blind rotation per independent coefficient and repack
gains for the existing gamma and residual join. This can avoid the
high CoeffsToSlots before the nonlinearity. PEGASUS's extraction,
reduced LWE key switch, LUT and repacking are the direct precedent.
[PEGASUS, Sections III and IV](https://eprint.iacr.org/2020/1606.pdf#page=5)

Use exact B279 `q0=16580609`, `q1=9007199253921793`, `q2=1099511922689`,
`k=23034`, and pre-ScaleDown chart scale `D=7·(2^51·k/q2)^2·2^19/q1`.
Grant a noiseless extracted phase `c` at any integer with `|c|≤D`,
in chart units `e=c/D`. For PBS degree `n` in `4096,8192,16384,32768,65536`,
compare integer multipliers `m=2,4` (existing ScaleDown and one further
exact doubling) with nearest-even logical address `RNE(2n·m·c/q0)`.
Check the signed interval fits within a negacyclic half-turn. Grant
arbitrary real table values, zero address noise and zero return error.
Allow either a direct constant per address or arbitrary common affine
side information, `table[address]+βe`. Charge any actual realization
of that side information before native ranking. General multi-output
interpolation, nonuniform encrypted addressing, and a paid smaller
LWE secret are outside this one-table probe.

Use the actual archived B170 degree-15 Chebyshev target and feature-zero
gamma bit patterns `70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e`.
Two pairs of inputs share an address within each pair and have the same
integer separation `w`. Try the first full cells from both ends of the
chart. Fix feature zero at `1413/1000` on the low pair and `3999/1000` on
the high pair. Verify each pair can have exact RMS energy `9+7e` in
squared feature units by placing the remaining energy after epsilon in
the other 63 real features. Use the B268 per-feature fitted error gate
`1/2000`, which is necessary for its complex gate. A collision requires
`|p(e+w/D)−p(e)−βw/D|≤2/(2000·γ·r0)`. Disjoint intervals for the common
slope reject the affine candidate. A nonempty intersection is weak
evidence from two tested pairs and requires a new feasibility gate, not
an admission. The continuous chart and the prepared fixture are distinct
domains. This witness tests the former using legal fixed-point phases.

Check extraction phase including negacyclic signs on a small exact
ring and record that any extracted coefficient's mask is a signed
permutation of all original mask coordinates. Price the direct
dimension-8192 per-coordinate Boolean-style GGSW layout, granting one
control per coefficient, one gadget level, rank-one output, one limb
and full uniform-mask seeding. Record the 32 independent lookups and
one protected repack as execution dependencies. The real ternary scope,
decomposition, address/return noise, exact broadcast, rotations, full
key union and security assessments would be additional costs. Report
these prices as models. Stop this direct family if small profiles fail
the exact gate and neither larger unmodified source dimension nor a
protected return under that price has evidence of a complete advantage.
Run only Python exact arithmetic on public data.
[Negacyclic half-domain PBS, FDFB §1](https://eprint.iacr.org/2021/1135.pdf#page=2)

## Correction to the witness generator

The initial run stopped before producing results when `3999/1000`
exceeded the available energy on a coarse high-address cell. Keep the
same cell and output gate. For an infeasible feature magnitude, use the
largest multiple of `1/1000` within the available energy at both ends of
that cell. Compute it by integer square root. This affects only the
constructibility of the shared feature witness.
