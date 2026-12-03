# B169 raw field gain discriminator

Freeze against `ef19cce`, before scanning the full model. The input is
the exact F40 dot of the independently quantized F20 query and key
operands used by B154 and B163. The direct candidate retains the B163
plaintext prime `t=70368744570881` and receives a free ideal routing
of those words into independent scalar slots. The real function is
`sigmoid(m/2^40)−1/2`. The next encrypted consumer uses the original
projected F13 previous/current values and accumulates `mean + D*gain`.
Keep the B154 64-feature and `1/2000` output contract. The frozen gain
interface is sufficient for the existing analysis, rather than a
necessary statement for arbitrary joint feature computation.

Permit distinct field polynomials per head, every public coefficient,
and signed odd factors. No input-dependent public choice or separately
issued sign, index, digit, division result, or gain is available. For
the scalar wrapped interface decode `center_t(P(m))/S` with `S=2^17`.
For an intentionally weaker obstruction allow gain error `9/100000`,
slightly larger than the B166 residual gain allowance. Screen public
scale alternatives `S=2^k` for `k=14,17,20,23,26,29,31`; changing S
cannot count as resizing a deployed profile without F13 fold accounting.

At positive or negative tail cutoffs k from 1 to 18, use rational
bounds on the sigmoid to enclose every legal integer code in a common
band of W values. If n distinct m must land in that band, degree is
at least `ceil(n/W)` for a nonconstant polynomial. Also cover `P/Q`
when P and Q are computed separately as polynomials, Q never vanishes,
and the centered decode is applied to the single modular quotient.
Require a second actual input whose acceptance band is disjoint.
Count the 32 measured-packet input pairs and the public complete
512 by 512 waveform separately, with independent head and shared
polynomial variants. A contiguous F40 interval through the observed
endpoint is a separately labeled broader contract. Uses of field
inversion and slot conversions have no zero-cost deployment claim.

For the ordinary no-wrap integer lift, the candidate instead evaluates
an integer polynomial N exactly and decodes `N(m)/S` without any
secret-dependent rounding or residue changes. Pick `d+1` actual words
at mutual consecutive spacing at least `H=2^35` and compare the
divided difference to a nonzero integer leading coefficient. Test this
scope through degree 255 and the maximum scale allowed at the tested
final F13 accumulation under this same one-field output contract. An
exact public common-divisor reduction may change H, so report the
gcd of differences of actual raw words. Modal folding, rational decoded
pairs, independent input digits, and other ciphertext spaces are
outside this restriction.

Use the measured B154 equivalent private-input workload and B167
small-key variant as latency and serialized-bank incumbents. Lower
multiplicative-depth and storage calculations only price a declared
native one-rescale-per-layer schedule and remain models. Close the
direct branch if the input-domain or native-budget screen falsifies
it. Avoid native compilation for a rejected interface.

## Frozen follow-up after the count

The integer-lift question is unchanged. Independent review simplified
the no-wrap check to two actual words `a,b` with disjoint gain bands:
`a−b` divides `N(a)−N(b)` for every integer polynomial N. Preserve the
earlier spacing evidence, and check the stronger contradiction on the
tracked B154 roster. Also look for a prime difference to strengthen
the witness for rational coefficients whose denominators are coprime
to that prime and whose evaluated numerators are integers.

The finite image bound need not exclude modular gain at a larger
scale. Before applying modular evaluation, freeze the literal archived
B154 per-head P47 coefficients, the public radius and the same raw
F40 words. Check `S=2^17` and `S=2^30`. Evaluate the original Chebyshev
recurrence over the actual field by rational residue conversion. A
centered code outside `±S(1/2+ε)` already refutes this transport of
the real polynomial. No full-grid approximation fit is selected by
this check. Independently price the full-vocabulary F13 fold at
S=2^30, which may fit without granting an encrypted approximation.

## Decision

Close the raw F17 field polynomial and the ordinary no-wrap lift. The
complete 512 by 512 waveform reproduces the B158 F40 digest and the 32
B154 packet records. A single polynomial for each head may vary by
head but must serve every token pair in its head. Head 2 alone has
25,048 distinct words at or below `−10*2^40`. All allowed F17 codes
for those words are in `[-65547,-65519]`, a band of 29 integers. A
positive input rules out a constant. Thus the per-head degree is at
least 864 and arithmetic multiplicative depth at least 10. Sharing a
single polynomial raises the degree lower bound to 951. The 32-packet
roster alone supplies no useful depth bound. [Waveform and witnesses](../../benchmarks/batch-169-raw-bgv-gain.json)

With `Q(m) ≠ 0` on the domain, any admissible code `c` for a modular
quotient `P(m)/Q(m)` is a root of `P−cQ`. The opposite-sign witness
excludes identically zero `P−cQ`. The count therefore also bounds
`max(deg P,deg Q)` in this representation. Depth applies when both
polynomials are produced by division-free arithmetic. The bound
permits public affine normalizations included in the polynomial and
uses the full range of sigmoid values. For cutoff k the positive
gain is between `1/2−1/(1+Σ_{j=0}^80 k^j/j!)` and `1/2`. Integer
code bounds follow using the relaxed gain allowance. The negative
case follows by odd symmetry.

| Workload and interpretation | Gain depth lower bound | Key evidence |
|---|---:|---:|
| Actual waveform, separate F17 field map per head | 10 | 88,611,344 B modeled for a Q12 relin and one Q11 fold key |
| Every F40 integer between observed endpoints, at the maximum legal uniform output scale | 24 | 198,194,288 B modeled for one Q26 relin |
| Paid complete B154 CKKS control | degree-47 gain | 81,795,910 B, 241.8895 ms |
| Paid B167 smaller-bank control | same degree-47 gain | 64,493,158 B, 262.5575 ms |
| Paid B168 shared-power control | same degree-47 gain | 64,493,158 B, 206.968 ms |

The field key models assume standard one-P singleton rows and one
rescale per multiplicative layer, with a dot and value product on
either side of the gain. They omit the rest of the candidate bank,
and the theoretical routing grant remains distinct from the paid
comparison. The broader interval needs degree at least 322,451,651,226
at F17 and 13,613,735 even at the maximum scale. It is a uniform
domain contract. The full-waveform result above only counts reachable
checkpoint words. B166's short protected transport remains a partial
pipeline at 144.821 ms and 150,223,920 B of serialized keys. All CPU
numbers are diagnostic. B168 is the strongest observed complete
comparison. It passed all four key draws with the same scale, Q0
output and 2,048-feature contract. Its raw comparison SHA-256 is
`d096f5998b8c80bf53d0a593d4197dd123256a6c664905fd4e74be8d318e10a2`.
[Paid B154](154-encrypted-projection-control.md) · [B166](166-projected-return.md) · [Paid B167](167-weighted-value.md) · [Paid B168](../../benchmarks/batch-168-shared-weighted-comparison-raw.json)

### The scale escape and the exact two-point obstruction

The largest legal uniform scale allowed by the final single-field
F13 fold is at most `3,010,366,854`, from the tracked nonzero feature
witness `(283,445,20)`. A fixed even scale of `2^30` really fits the
full-vocabulary value envelope. Its maximum signed numerator bound
is `25,604,760,595,271`, below `floor(t/2)=35,184,372,285,440`.
The larger scale weakens finite-image counting, so a general residue
polynomial on the finite waveform still needs a different obstruction
or an explicit construction.

For the ordinary integer numerator polynomial `A`, two opposite-sign
roster words suffice at each head. They demand different accepted
numerators, yet `a−b` divides `A(a)−A(b)` and the latter magnitude is
strictly below `|a−b|`. The largest possible output difference using
the allowed S is below `3,011,000,000`; each witnessed input difference
exceeds it. The proof applies at every degree when the integer final
values are the interpreted centered codes. At head 2, an actual
prime difference `3,458,895,393,311` additionally rules out rational
coefficients with denominator coprime to that prime, provided both
final codes are integers. In particular the archived binary64
coefficients and small public head radius introduce no such prime.
The separate spacing check retains 256 distinct actual nodes per
head with successive differences at least `2^35`. The original
divided-difference test and the raw-coordinate gcd checks agree.

Literal modular conversion of the archived real P47 fails all 256
roster gains at both F17 and `S=2^30`. For example, at `S=2^30` the
head 5 lane 12 witness gives centered code `35,006,144,939,212`
against a permitted magnitude at most `536,967,548`. The bound uses
the sigmoid range with the same error allowance, and the recurrence
is exact over `F_t`. This rejects replacing fixed-point scale
management with public field inverses on the same polynomial. A new
wrap-dependent finite-field polynomial, an independently provided
secret digit, explicit protected rounding, and a different output
representation have separate costs and are outside the result.

Word-level prime-power digit extraction and high-rank BFV polynomial
evaluation already provide distinct mechanisms. The scoped result
concerns the actual split-prime single-coordinate gain interface
under its acceptance band, rather than a claim of novelty for the
root or divisibility arguments. A useful next prescreen would price
protected coarse-coordinate production with an explicit digit
extraction primitive, then require it to beat the paid CKKS ingress
and gain jointly before attempting another direct field evaluator.
[Prime-power digit extraction](https://eprint.iacr.org/2022/1363) · [High-rank Galois polynomial evaluation](https://eprint.iacr.org/2023/1304) · [Functional CKKS](https://eprint.iacr.org/2024/1623)

The exact model ran on macOS ARM64 with Python 3.12.0 and NumPy 2.3.5
under a single numerical worker. The cheap verifier recomputes the
tracked roster witnesses and residue comparisons and checks the
arithmetic from archived tail counts. The full checkpoint scan
independently regenerates the counts and the vocabulary value envelope.
Independent review regenerated the head-2 waveform directly from the
checkpoint using the standard library. It matched the 32 roster words
and the warmup word, all 18 tail cutoffs, 262,142 distinct words, and the
degree-864 witness. The reviewer also corroborated the S=`2^30` value
width and supplied the all-degree two-word obstruction.

```sh
env OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  uv run --no-project --offline --with 'numpy==2.3.5' python -B \
  -m experiments.stories_raw_bgv_gain --checkpoint \
  ../prune-fhe/build/session-v2/assets/stories260K.bin
python3 -B -m experiments.stories_raw_bgv_gain --verify
```
