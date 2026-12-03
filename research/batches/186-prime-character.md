# Batch 186 · Prime-aligned characters preserve addresses and expose fragile readout

Use a root of the actual B178 low prime order directly in an
odd split plaintext field. This removes the second
componentwise rounding step of the power-of-two address path.
Both clear interpolants exactly recover the nominal gains,
and both fail at every checked adjacent phase. Their priced
protected computation also misses B168's complete budget
under the frozen native one-P singleton schedule. Close both
nominal readouts as deployment candidates. [Frozen specification](186-prime-character-spec.md)

The first split prime is 593,736,279,293,953. It is
`1 + 9·32768·2013265921`. The selected root
`135647767797141` has exact order `2013265921` because
that order is prime, the root has the stated power equal to
1, and its first power differs from 1. In each block-binary
key factor, at most one term contributes. Multiplying these
factors and the body character gives the character of the
actual modular phase. This uses the same known product idea
as SPRU, with an exact odd field instead of its approximate
complex field. In the small two-pack slot replay, all 512
values match literal evaluation of the phase first. The toy
uses independent public masks per lane and includes partially
filled groups. [SPRU](https://eprint.iacr.org/2025/651) ·
[Exact source and fixture](../../experiments/prime_character_return.py)

## Nominal success and one-cell failures

Each head has a degree-32 ordinary interpolant, or a Laurent
interpolant with maximum absolute exponent 16 when the
reciprocal character is also supplied. All 264 nominal F40
words give their exact F30 output codes. The separately
projected F13 value fold fits the signed field and passes all
2,112 feature checks, including warmup, with maximum error
0.000297932. Both fits were then tested at the two nearest
different residues of each input. Each fit failed all 528
checks. Every perturbed point is within the input phase
envelope used by the earlier interface.

For example, head zero of token pair `(259,421)` has nominal
residue 354,323,921 and F30 gain code 536,857,135. At residue
354,323,920 the degree-32 fit instead produces signed code
25,618,653,945,551. The reciprocal fit produces
−179,331,537,682,579. This is a deterministic falsifier of
the chosen exact nominal interpolation. It gives no frequency
of failure for encrypted draws and no lower bound for every
field polynomial that meets interval targets.
[Exact clear gains and failures](../../benchmarks/batch-186-prime-character-return.json)

## Paid initializer model

There are 64 blocks per ciphertext across its two BGV rows.
Five column reductions and the row swap reduce each of the
four packs. A two-level product finishes the phase, yielding
27 ciphertext products at depth eight. Computing both
characters doubles this work and reuses the selector and key
identities. The ordinary degree-32 read uses five layers.
The reciprocal representation can use four. Both reserve one
layer for the wide value multiplication.

| Cost screen | Ordinary | Reciprocal |
| --- | ---: | ---: |
| Phase ciphertext products | 27 | 54 |
| Maximum Q cap | 14 | 13 |
| Coefficients of the twelve issued selector ciphertexts | 47,185,920 B | 44,040,192 B |
| Known ingress, max relin and just first rotation key | 129,763,056 B | 114,034,416 B |
| B168 complete serialized key budget | 64,493,158 B | 64,493,158 B |

The two high keys cover different operations, even if the same
physical bank is reused across both character trees. The
subtotal favors the candidate by leaving out the remaining
keys and layout changes. It covers the declared 64-bit
coefficient format. Different decomposition, rotation
composition, secret grouping and smoother readout require
separate admission. Native output precision and joint key
security remain open.

## Reproduce

The following exact Python 3.12 replay includes the toy packed
identity, choice of primes, finite nominal words and their
neighbors, value fold, and key-size arithmetic. It uses
the existing B154/B132 fixtures and no private keys.

```sh
python3 -B -m experiments.prime_character_return |
  diff - benchmarks/batch-186-prime-character-return.json
```

Prioritize alternatives that tolerate small modular phase error
by construction. B184 supplies a guarded chart given an
accurate protected address. Approximate characters as in SPRU
provide a different smooth representation. A candidate must
fund the protected initializer alongside a full value
comparison, instead of granting either side.
