# Batch 057 independent review

Both wider two-residue profiles failed at the first nonlinear operation. The
full-level input, gate map and up map passed in all twelve lane/key observations.
Every square then disagreed in all 8,192 slots. Neither profile qualified for a
latency comparison or held-out expansion. The retained profile also failed
before its terminal one- and two-limb checks could run. The native one-limb
decoder has a separate fresh-encryption obstruction at these plaintext primes.
[Frozen protocol](../batches/057-wide-bgv-ffn.md) ·
[Raw receipt](../../benchmarks/batch-057-stories-ffn-wide-bgv-m1max.json)

## Reproduction and scope

I independently parsed the raw integer values, checked the three hashes against
the retained artifacts and reran `TestBatch057WideBGVDecoder` from the compiled
binary on Darwin ARM64 with `GOMAXPROCS=2`. That test passed. I reviewed the
recorded encrypted run without rerunning it. The frozen source base is
`4301e4ac32b750e548fd2fd7e772a639a1c2be53`. The receipt uses Go 1.25.2 and
Lattigo 6.2.0. The fixture hash is
`35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f`, the compiled
binary hash is `246cdb3314752d1d65d12c55920f98f71a121c2607d25aeac67450fd0f7e8ada`,
and the source hash is `21e3492c5abc9771bcbae59a8691ec28d2a82fe35443d40a6c6319298c0a60b1`.
The source digest covers the wide BGV test followed by its shared Batch 055
field-jet helper file. All draws use fresh cryptographic entropy on the same
first 32 public held-out queries. Each profile has three independent keys per
lane. The 8,192 slot comparisons under one draw share its ciphertext and key.
[Wide BGV test](../../experiments/quantized/stories_ffn_wide_bgv_test.go) ·
[Shared helpers](../../experiments/quantized/stories_ffn_field_jet_test.go)

| Profile | Exact `QP` product | `log₂(QP)` | First erroneous pipeline stage | Fresh zero coefficient wraps |
|---|---:|---:|---|---:|
| Standard, four rescales | 13152084624645426554548194721658618658607113354276332909069172737 | 212.998690 | Square at level 3 in 6/6 | 318–369 |
| Retained scale-invariant | 13164287545674777555531096764494497269238092666765589849214074881 | 213.000028 | Square at level 2 in 6/6 | 315–391 |

Each fresh level-zero zero and input probe disagreed in all 8,192 slots. The
coefficient-wrap oracle on zero reproduced the whole native decoded vector in
all twelve probes. Each `square`, `fourth`, `weighted_fourth`, `gated` and `down`
record has 8,192 mismatches, so no encrypted CRT reconstruction was performed.
The passing gate and up maps grew the log₂ maximum centered physical phase
difference from at most 3.71 at the input to 111.18–112.11 in the standard
profile and 102.92–104.02 in the retained profile. At square it was
156.00 and 171.79–172.50, respectively. These are centered differences from
the encoded reference modulo the active `Q`. After a residue failure they
cannot identify the unwrapped integer noise. The recorded first standard
square combines tensoring, relinearization and a rescale. The retained square
combines scale-invariant tensoring and relinearization. The evidence localizes
failure to these boundaries and leaves the components for a controlled follow-up.
[Stage inspection and product code](../../experiments/quantized/stories_ffn_wide_bgv_test.go)

Both profiles stay below the 214-bit screen taken from Bossuat et al. Table
5.2 for ordinary LWE with uniform ternary secrets. The realized sampler uses
`P=2/3` for the ternary nonzero probability and rounded Gaussian coefficients
with sigma 3.2 and bound 19.2. The standard lane exposes 14 Galois keys at level
4 and ten at level 0, plus level-4 relinearization. The retained lane has 24
level-2 Galois keys and level-2 relinearization. Keys are distinct across lanes.
The pinned retained profile checks its Q/P primes are disjoint from the
internal tensoring basis. The screening budget leaves the joint related-key
transcript and security matching against the degree-16,384 CKKS control
unresolved. [Security guidelines, Table 5.2](https://cic.iacr.org/p/1/4/26/pdf) ·
[Lattigo’s BGV parameter construction](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/params.go)

## Exact decoding and scope of the proof

Lattigo’s coefficient form lifts the scaled plaintext residue `M` by
`T⁻¹ mod q`. Fresh symmetric encryption adds the coefficient error `E` to
that phase. The native one-limb decoder multiplies by `T` and centers before
reduction modulo `T`. It then inverts the public scale and applies the
batching transform. Therefore it reads `M + T E − kq mod T` with
`k = floor((M + T E + floor(q/2))/q)`. The two Lean statements correctly
capture the coprime wrap criterion `T ∣ k` and a sufficient positive-wrap
failure at zero. In the supported fresh distribution `|E| ≤ 19`, the wrap
quotient has magnitude far below either `T`. Thus the criterion reduces to
zero wraps for the full coefficient vector. For odd `q`, the native midpoint
range is `[-(q−1)/2,(q−1)/2]`. Multiplication by the public scale and the
invertible plaintext NTT preserve exactness of the full vector. The local
pinned Lean import and `#print axioms` audit passed for all three statements.
The residue and wrap lemmas depend on `propext`, `Classical.choice` and
`Quot.sound`. The support collision depends on `propext` and `Quot.sound`.
[Lean statements](../../Mollu/BGVDecode.lean) ·
[Pinned encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go) ·
[Pinned symmetric encryption](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/encryptor.go)

At the realized `q₀=2305843009208795137`, `q₀/(2T)≈6.90571` for both primes.
The fresh zero coefficient accepts `E=±6` and rejects `E=±7`. Positive error
seven also wraps throughout the considered `T < q ≤ 2^61` range. The sampler’s
fast strip admits magnitude seven for the raw low-31-bit word `2127430754`
with either sign bit. A lone nonzero wrap coefficient turns into a nonzero
error at every plaintext root. Even a one-hot slot of value 1 at scale 1 has constant coefficient
`8192⁻¹ mod T`, which is approximately `0.999878 T` for either prime. Positive
error six already wraps that coefficient. Enumerating the pinned fast path
under independently uniform PRNG words gives probability at least
`168298024 / 2^32` per zero coefficient of immediately sampling a wrapping
error. Under that explicitly idealized byte-stream model, full-vector success
is at most `10^-142.21`. The recorded counts come from fresh encrypted draws.
[Pinned Gaussian sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go)

At the realized modulus an even stronger support witness holds. The pair
`(M,E)=(0,+7)` and `(M,E)=(14T−q₀,−7)` produces the same physical phase `7`
modulo `q₀`. The alternative residues are `31483913546317837` and
`31483913554804749`, respectively. Holding the same mask and every remaining
coefficient fixed gives an identical full ciphertext for distinct allowed
messages. This rules out everywhere-correct single-ciphertext decoding on the
full field domain and fresh error support at that prime. A smaller promised
coefficient domain or a different distribution would need a new construction
and analysis. `phase_support_collision` formalizes the underlying congruence
with explicit inequalities. The support argument uses no probability estimate.

The fresh obstruction leaves particular evaluated terminal ciphertexts open.
For a level-one input with `Q=q₀q₁`, write `r=center_Q(T φ(c))` and
`ρᵢ=center_q₁(cᵢ)` in coefficient coordinates. The normalized rescaled phase is
`(r−T(ρ₀+ρ₁s))/q₁ mod q₀`, with exact coefficient division and new metadata
scale equal to the old scale divided by `q₁ mod T`. A fresh approximation to
the residual distribution need not hold for this expression. The existing
driver properly bypasses the scale-invariant no-op `Rescale` for its
prospective terminal test. This proof review establishes the scalar arithmetic
boundary. The decoder regression supplies sampled correspondence for that
boundary. The Lean statements leave the sampler, NTT implementation, tensor
noise and full backend correspondence outside their interfaces.
[Pinned coefficient rounding](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/scaling.go) ·
[Pinned BGV evaluator](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/evaluator.go)

## Transport and practicality

The native bytes below sum one request and reply over both BGV lanes. The
no-header counts pack each coefficient at its actual prime's integer bit
length. The matched Batch 056 blocked real control has `N=16384`, seven input
limbs, one output limb, and exact Q bit lengths `[48,35,34,35,35,35,34]`.
The controls share the released workload shape and original-model error
contract. The BGV computation adds exact integer recovery as a requirement.
[Batch 056 raw control](../../benchmarks/batch-056-stories-ffn-matched-blocked-m1max.json) ·
[Exact BGV model gate](../batches/055-degree-eight-exact-width.md)

| Configuration | Native request + reply | Strict coefficient packing | Disposition |
|---|---:|---:|---|
| B056 blocked real CKKS | 2,097,884 B | 1,245,184 B | Qualified control |
| B057 standard, one output limb | 1,574,264 B | 1,036,288 B | Measured sizes of incorrect BGV outputs |
| B057 retained, three output limbs | 1,574,264 B | 1,482,752 B | Measured sizes of incorrect BGV outputs |
| B057 retained, two output limbs | 1,312,120 B | 1,236,992 B | Conditional geometry |
| B057 retained, one output limb | 1,049,976 B | 991,232 B | Conditional geometry |

The shortened retained sizes use the recorded 318-byte overhead per ciphertext
and the corresponding ordered prefix. Neither shortened output was produced
by the frozen run. At three retained limbs, native-format geometry would save
24.96% against the native-format CKKS control, while strict geometry would cost
19.08% more against strictly packed CKKS. Even two retained limbs save only
8,192 bytes in the strict comparison, about 0.66%. The serialized key banks
sum to 123,232,844 B for the two standard lanes and 78,661,964 B for the two
retained lanes. These geometry and key-size results do not establish a usable
advantage given the failed release gates. No latency or memory-residency
comparison was collected.

## Decision

Close the two frozen profiles as failing implementations of the exact release
contract. Keep the general exact model, the finite width result, and the
fresh-decoder obstruction. The next discriminating experiment should fork the
same passing gate ciphertext and separately inspect the raw degree-two square,
relinearization and rescale. The corresponding scale-invariant fork can isolate
tensoring and relinearization at unchanged Q. A narrower modification should
follow the first failed boundary and retain the same exact residues and budget.
The known LSB/MSB equivalence and BFV/BGV multiplication and noise-management
methods are prior art. This batch contributes a backend-bound decoder scope
check and a reproducible negative result for the two full-ring profiles.
[BGV modulus switching](https://eprint.iacr.org/2011/277) ·
[Alperin-Sheriff and Peikert, Appendix A](https://eprint.iacr.org/2013/372) ·
[Kim, Polyakov and Zucca](https://eprint.iacr.org/2021/204)

```sh
python3 - <<'PY'
import json
import math
from pathlib import Path

raw = json.loads(Path('benchmarks/batch-057-stories-ffn-wide-bgv-m1max.json').read_bytes())
for lane in raw['profiles']:
    q, p = lane['q'], lane['p']
    requests = [request for key in lane['key_draws'] for request in key['requests']]
    assert len(requests) == 3
    assert all(request['first_pipeline_residue_failure'] == 'square' for request in requests)
    for request in requests:
        stages = {stage['stage']: stage for stage in request['stage_observations']}
        assert all(stages[name]['mismatches'] == 0 for name in ('input', 'gate', 'up'))
        assert all(stages[name]['mismatches'] == 8192 for name in
                   ('square', 'fourth', 'weighted_fourth', 'gated', 'down'))
    print(lane['profile'], lane['plaintext_prime'], math.prod(q + p))
    input_bits = sum(limb.bit_length() for limb in q)
    native = requests[0]['request_bytes'] + requests[0]['unreduced_reply_bytes']
    print('native lane bytes', native)
    print('strict lane bytes by exit count', [
        8192 * 2 * (input_bits + sum(limb.bit_length() for limb in q[:exit_count])) // 8
        for exit_count in range(1, min(3, len(q)) + 1)
    ])
PY
```
