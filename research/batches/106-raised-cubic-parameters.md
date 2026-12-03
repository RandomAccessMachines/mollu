# Batch 106 two-lane cubic at stronger parameter settings

Frozen on 2026-12-03 KST at `1b6d2f2` after the Batch 102 address
and lane results, before generating this test's key banks.
Test whether the smaller cubic operator survives a parameter
setting closer to published attack-cost reference rows. Keep
the table, 2,048-point coarse address lattice, two-token
output fit, fixed lane caps and ten-step gate. Use the exact
held-out public packet roster from Batch 102 with two new
short/long key draws. This is a standalone lookup comparison
with numerical tests at stated distributions.
[Parameter screen](104-cubic-security-screen.md) ·
[Fixed gate](099-cubic-joint-noise.md) ·
[Aligned multi-output rotation](https://eprint.iacr.org/2024/323.pdf#page=12)

Use degree 2,048, GLWE rank one, a 630-dimensional short LWE
key with blocks of size two and a zero state, normalized
short encryption noise `2^-15`, and GLWE noise `2^-50`. The short
key remains the prefix of the ring extraction key. These
settings resemble published short-key and independent binary
screening rows. Concrete security for their related exposure
remains open. Set one profile to two base-`2^15` digits and the
second to three base-`2^11` digits. Share the same key draw and
original encrypted packets within each pair, with two independently
issued alternative rotation banks. Alternate the first profile by
probe and draw.

Recompute the public compensation over the two fractional
mask words and their zero state. Use the best common threshold
with the same tie order as Batch 102 and divide the expected
error by three. Since the same coarse modulus is used, the
native degree-2,048 rotation has steps divisible by two.
Place two output polynomials in the even and odd coefficients
of each accumulator. Extract the four retained cubic coefficients
from two rotations and recompute the realized signed address
from the rounded ciphertext.

Each arm must meet all four fixed lane caps, the ten-step
condition and the `5e-4` sampled feature gate. A
scope failure only diagnoses the stated profile. Record raw
payload for both arms, whole local evaluation cost, slope and
intercept error together with the other two lanes, and trusted
centered-lift carry counts. Operation time includes public
rounding, both rotations and four sample extractions. Key
setup, client checks and carry summaries are outside the
timer. Without an exclusive reservation the timings are
diagnostic.

The expected modeled key payloads are 78.75 and 118.125 MiB.
Against the existing 231 MiB gross difference, the respective
raw allowances for all bridges are 152.25 and 112.875 MiB.
The word proxies for eight heads are 165,150,720 and
247,726,080 before bridges, on a different arithmetic stack
from the CKKS proxy. A full paid return at the declared
precision, and comparable security, remain separate gates.

## Outcome

The two fresh key draws produce 376 paired evaluations. Both banks
reuse each draw's actual packet and choose identical addresses.
The maximum displacements are seven and eight for both profiles.
Every sampled feature passes, and only three digits satisfy all
four fixed lane caps. The two-digit path has 116 recorded lane
exceedances. The three-digit path has none.

| Digits | Raw bank | Peak sampled feature error | Median per-head diagnostic CPU by draw | Strict gate |
| --- | ---: | ---: | --- | --- |
| 2 | 78.75 MiB | `1.7164e-4` | 40.168, 40.393 ms | Fails lane caps |
| 3 | 118.125 MiB | `1.4053e-5` | 55.541, 55.298 ms | Passes |

Each serialized bank is 40 bytes larger than its raw payload.
The three-digit lookup has near parity in the existing gadget-word
proxy before any conversions. This is a local speed and measured
precision result at the stated parameter profile. Both encrypted
bridges, application compatibility, and a security comparison are
unresolved. The independently computed attack-cost proxies do
not cover the joint transcript. The largest absolute centered
lift carry at three digits is 26. Independent sorting of the
actual lifted phases requires real scalar degree at least 62
and 69 in the two draws for a common four-lane decoder. Even
lane-three-specific decoding requires degree at least 37 and
33 at the stated return tolerance. This extends Batch 103's
restricted depth failure to the raised passing bank.
[Raw results](../../benchmarks/batch-106-raised-cubic-raw.json) ·
[Paired replay](../../benchmarks/batch-106-raised-cubic-replay.json) ·
[Independent review](../reviews/batch-106-independent.md)

```sh
mkdir -p .check/b106
(cd experiments/quantized && GOMAXPROCS=2 go test -mod=readonly -p=1 -c -o ../../.check/b106/quantized.test)
(cd experiments/quantized && GOMAXPROCS=2 GOGC=100 GOMEMLIMIT=2000MiB \
  MOLLU_B106_FIXTURE=../../benchmarks/batch-102-categorical-cubic-fixture.json \
  MOLLU_B106_RECEIPT=../../.check/b106/fresh.json \
  ../../.check/b106/quantized.test -test.v -test.run '^TestBatch106RaisedCubic$')
python3 -m experiments.stories_raised_cubic \
  | diff - benchmarks/batch-106-raised-cubic-replay.json
```
