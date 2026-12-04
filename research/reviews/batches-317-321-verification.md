# Batches 317–321 · Integrated verification

`tools/verify.sh` and `tools/check-independent.sh` passed at
`be51dd07d0344fa21736d87a49eef92664a5a670` on Apple M1 Max
macOS 27.2.1 ARM64, with Lean v4.29.1, Go 1.25.2, Lattigo 6.2.0,
and Python 3.12.10. The local verification lease was
`1e38cc86-50b8-4945-989d-9a62e8adc7c5`. The publication adds
this record after checking the source and evidence.

| Executed check | Outcome |
| --- | --- |
| Lean replay, axiom audit and theorem interface snapshot | Passed |
| B317–318 exact sizing, B319 native archive and B320–321 exact phase replay | Passed |
| Python and Go suites | 109 Python tests and both Go packages passed |
| Standalone Nanoda | 34,855 declarations checked without errors, with `propext`, `Quot.sound` and `Classical.choice` |

The first full run failed its historical B242 replay because the
new codec setup had edited a pinned source file. The repair restores
the exact B242 bytes and derives the B321 smaller-message setup in
its own helper. The existing B242 replay now passes with its
original source and archive checks. A new B321 regression on the
repaired code passed one transparent and four fresh masked requests.
Independent integer replay checked 20,480 logical square outputs
with zero observed wraps and the same 23,563,360-byte frames.
Timings and cryptographic security were outside these checks.
[B319 independent review](batches-317-319-independent.md) ·
[B321 independent review](batches-320-321-independent.md)

Local logs and the fresh regression receipt are under
`.check/b321-final-v2/`. SHA-256 digests are
`f12970b9e57c6077fd0a7ff32209510f9aa3ec786cca2c47fc751ece645844ef`
for the full verification,
`dbad118ffcd63f5d41d89f6c19c6597f800f411afa5ec6ed2362b358804f5317`
for Nanoda, and
`fc5197aa85d255459090e259c6777ac21317308545b2225bf4500a68c4ce0619`
for the fresh B321 receipt.
