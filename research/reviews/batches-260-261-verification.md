# Verification for Batches 260–261

`tools/verify.sh` and `tools/check-independent.sh` both exited zero
at [integrated source ea6d9e9](https://github.com/RandomAccessMachines/mollu/commit/ea6d9e9e7b499c9d6e9d56554bcdb54f0db9103c).
The Apple M1 Max ran macOS 27.2.1 ARM64, Lean 4.29.1, Go 1.25.2,
CPython 3.12.10 and NumPy 2.3.5. The new affine obstruction
matches its frozen statement. The theorem-interface and axiom
audits, 91 Python tests, both Go suites and archived campaign
and exact replays passed. Nanoda checked 34,792 declarations
without errors. The B235 replay used the pinned local BatchBoot
archive. [Next-batch scout](../handoffs/projected-mask-span.md)

The two new experiments use exact models. The B260 receipt and
independent tests reproduce its trace distinction, masked wrap
and modeled receiver ledgers. B261's witnesses use the two
ordered primes of the priced split profile. Its Lean statement
is the universal affine obstruction. These replays supply no
new native encrypted timing. [Decisions and reproduction](../decisions/batches-260-261.md)

The local gate output SHA-256 is
`af5b6357d013364c5b3db6afa69cbdc5235505e8a74dd5b425ec33435f417187`.
The independent gate output SHA-256 is
`4eba1347e22d5560b0b55982f5d1594ab452d381ea1721d28c836eb6e08fb26e`.
