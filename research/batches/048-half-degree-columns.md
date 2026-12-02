# Batch 048 physical ring reduction pilot

The 8,192-degree two-prime BGV and CKKS controls tie on wire size.
Freeze a half-degree feasibility test at the same 512-query model
contract. Reuse the archived pilot rows, every hidden and final
score, the 0.25 raw gate, the all-extrema warmup and symmetric
encryption. Reuse the scalar-column arithmetic and the physically
unchanged sparse encoder within each chosen ring. Keep 64 request
and ten response ciphertexts, with degree four at release.

Use the following ordered Q chains. P is empty, N is 4,096,
and all explicit primes admit a 16,384-th root.

| Arm | Q | Scales and drops |
| --- | --- | --- |
| BGV two primes near the screen limit | 9007199254429697, 9007199254364161 | Exact scale one, one terminal drop |
| BGV narrower two-prime control | Lattigo's two-prime 52-bit selection | Exact scale one, one terminal drop |
| Standard CKKS same-moduli control | 9007199254429697, 9007199254364161 | Input 2^22, unrescaled |
| Standard and real CKKS with a small first drop | 4503599627124737, 274860982273, 65537 | Input 2^26, drop 65537 after the hidden stage, retain both remaining primes at release |

At this exact early-drop basis, the CKKS scale after the first
square is 2^52/65,537. The ideal centered output window permits
131,067 integer units in either direction at the second square
scale. This is an arithmetic headroom test and leaves input noise
and actual rounded lowering open. The ordered products of both
explicit bases are strictly below 2^106. The usual ordinary
ternary modulus ceiling is a screen. It does not establish
concrete security or equivalence across ring degrees or types.
[Bossuat et al. Table 5.2](https://cic.iacr.org/p/1/4/26/pdf)

At the proposed degree, the measured serializer shape forecasts
10,052,044 B for a two-input-limb arm that returns one limb and
15,886,172 B for the early-drop control. A two-prime arm keeping
both limbs will differ. Both have empty evaluation banks. The
full-degree per-coefficient no-wrap envelope for exact BGV still
exceeds the screen, so passing the pilot will supply sampled
precision evidence.

Use two fresh keys per profile, one 512-query archived pilot
observation and one 512-query extrema warmup per key. Preserve
failures by stage. The pilot alone cannot establish a strong
comparative speed claim. Follow it by matching the strongest
same-degree CKKS geometry that passes, and also retain the
passing 8,192-degree controls when ranking physical costs.

## Stronger controls after the first pilot

The 106-bit BGV arm passes and the 104-bit arm fails the final
gate. The same-Q fixed-scale CKKS control misses the extrema.
Both three-prime early-drop CKKS controls pass. Before timing,
test whether a more asymmetric allocation can also keep CKKS
to one returned limb or two input limbs.

For both standard and real CKKS try the following ordered chains.
Both products remain below 2^106. Keep the same pilot sampling.

| Q | Exact input scale | Drop schedule |
| --- | ---: | --- |
| 1152921504606830593, 70368743669761 | 3·2^32 | Drop the last prime after the first stage, then keep the single remaining limb |
| 288230376150876161, 8273921, 33538049 | 83·2^22 | Drop after the first stage and after the second stage |

Select a passing standard and real CKKS control by smaller
wire followed by complete pilot time. Keep the degree-8,192
standard two-prime control from Batch 047 separately. Charge all
axes at the same client payload, including setup and the wider
secret word count. A failed arm remains diagnostic.

## Frozen four-arm comparison

Both asymmetric two-prime CKKS arms fail. Both three-prime,
two-drop arms pass and return one limb with fewer bytes than
the respective early-only control. Freeze A=`bgv-n4096-106-drop`,
B=`std-n4096-two-drops`, C=`ci-n4096-two-drops` and
D=`std-120-s25p58-drop-sparse` from Batch 047 at degree 8,192.
Use ABDC, BCAD, CDBA, DACB for four independent key blocks.
Run the fixed Batch 047 validation groups of 512 queries twice
per block and warm up each arm on all extrema. Those groups
are disjoint from the half-degree pilot and were used earlier at
the larger degree. Use fresh cryptographic draws. Allow one run
of this specified comparison. Applicability requires every
sampled gate, and a practical experimental advantage requires
at least 5% lower paired median time, a lower median at every
key block, and lower serialized bytes. A three-prime alternative
gets credit for its actual compact response and empty bank.
Keep timing diagnostic without a compatible reserved campaign.
