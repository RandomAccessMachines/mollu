# Batches 317–319 independent review

B317 misses its preregistered public envelope on one panel. B318's
least eligible replacement prime restores that envelope without
changing the stage scales or frame widths. B319 then passes the real
CI classifier and live-square gates on one transparent draw and six
fresh masked draws. The archived inputs contain 4,096 logical queries
each in an N8192 ring. All 57,344 centered terminal coefficients match
the unwrapped product after the public center subtraction.

## Directed screening and selection

I regenerated all four panels from the pinned trained model and input
fingerprints `d347925` uses. In the ideal CI chart, writing the power
basis as `1, X^j + X^(−j)` makes the real slot mean the constant term.
Discrete orthogonality gives `2 Σ(j>0) a_j² = Var(slots)`. The largest
squared coefficient after a public center is therefore bounded by
`max((mean − center)², variance/2)`. The `Y=X²` chart takes the same
coefficients to even positions and repeats the root sequence modulo
16384 in the larger chart. It does not shrink the physical degree.
I recomputed the moments as integer sums and sums of squares, and
checked all seven stage positions using the actual nearest-even
128-bit scale sequence and the larger physical or tagged scale.

Independent split-grid enumeration excluded all 45 and 23 earlier
candidates for B317's second and first divisors respectively with
Fermat witnesses. Both selected divisors have the nearest required
order and root. The only exact guard miss was the public_1 centered
square, with ratio in `[0.375048196229432, 0.375048196229433]`.
That interval encloses the analytical upper envelope. It gives no
lower bound on a coefficient peak and does not imply a wrap.

For B318, the larger public-panel requirement gives the least active
square modulus `113902690940888595821481457709233151977583` by upward
square root. A second upward rounding gives required keep limb
`709405579511007064`. The first split-grid point `709405579511037953`
is composite by base 2. The next is the selected `709405579511070721`.
As an independent primality check, base 17 has full order from the
factorization of `p−1` with distinct prime factors
`2, 3, 5, 159539, 282707`. Its width is 60 bits. The exact squared
ratio test passes all 28 panel/placement guards for B318. The tightest
bound is in `[0.374999999999966, 0.374999999999967]` for public_1.
This is minimal for the specified envelope, fixed profiles and prime
roster. A tighter envelope or different scale layout could require
less modulus. B319's measured public coefficient peaks use only
0.0202342 and 0.0208468 of the active square modulus. A separate
inverse transform of the two clear panels agrees with those encoded
peak measurements to within `5e−16` relative on this host. The latter
is a numerical cross-check of the public encoding gate.

## Full phase and sparse decoder

In the pinned Lattigo v6.2.0 decoder, `maxCols = NthRoot/4 = 8192`
and `LogSlots=12`, so CRT reconstructs the coefficients with gap 2.
At the ordinary roots the two full-ring representatives of each
logical root differ by sign. Sparse decode reads the even part of
the inverse-symmetric phase, evaluated in the smaller chart. The
native evaluator squares the full phase. Writing it as `U=E+O` with
even and odd parts makes the even output `E²+O²`. Masked draws have
nonzero coefficients in all 4,096 odd positions of the pre-square
phase. Their sampled normalized odd evaluation peaks at about
`1.585e−5`. This gives an odd-square contribution below `2.52e−10`
in the numerical replay. The transparent draw has zero odd part.

For the exact arithmetic check I expanded the CI vector to the
ordinary degree-16384 negacyclic basis. I used modular transforms to
check that the restored recorded contrast squares to the recorded
centered square plus the integer square center, modulo the first
four Q primes. Four were sufficient. Their 181-bit product exceeds
an absolute coefficient-difference bound of at most 143 bits.
Congruence at every transformed coordinate therefore implies the
integer identity, and selected direct signed convolutions agree.
The fourth prime is verifier scratch from an earlier level. It is
absent from the native square reply. This establishes zero terminal
wraps for those runs. It does not characterize internal roundings
in the two preceding divisions.

I independently recomputed all 28,672 recorded contrast slots and
28,672 square slots, checked finite complex error and integer
rounding, and reproduced the archived worst-coordinate statistics.
The largest contrast and final-square errors are approximately
`1.56443e−5` and `0.13873972` against gates `0.25` and strict `0.5`.
The largest square imaginary magnitude is `4.431e−8`. Squaring the
recorded decoded contrast changes the final square by at most
`1.262e−7` in absolute complex magnitude. Separate sparse FFT views
of both archived phases agree with the native slots within `1.1e−7`.
I verified the extrema and flags for the earlier stages, whose full
slot arrays are omitted from the receipt. The native projection check
covers 819,200 retained NTT words per draw and checks no aliasing.

## Cost and evidence boundary

The native tight frames are 28,442,656 request bytes, 3,993,632
original-score bytes and 1,271,840 square bytes, totaling 33,708,128.
The request uses 128 full-Q polynomials and the two replies contain
50 two-limb and nine three-limb polynomials. The independent shape
calculation includes 32 bytes per frame. Empty P, fresh symmetric
inputs and zero evaluation-key bytes are all preserved. The exact
input Q product is `24506836775412143835990253278122386836089325983441310440040431617`
and lies below `2^214`. The ordinary table comparison remains a
screen. Sampler and ring-specific attack costs and matched security
against B316 remain open. The 23,563,360-byte B316 exchange costs
about 30.10% fewer bytes under these native packet formats, with
no paired latency, network throughput, or measured residency claim.
The result qualifies a comparator. It establishes no new primitive
or uniform complex precision certificate.

## Reproduction

Frozen B319 revision `8387b1b8c90f27aba6f3c5b47fdb96a89c6873b2`.
The first execution at `6ec3421` left an incomplete receipt with no
public panels or draws. The successful source `d62d4ade7044e0ab5fcc31decb37b36ed00f23d8`
only adds initialization of the `big.Int` destinations dereferenced
by centered CRT. It preserves the profile and acceptance policy.
Uncompressed successful raw SHA-256
`24fb8c59fccf9ad68445c831608b5a4edc3de53d807b80fbad0f08579d4430e3`.
The binary SHA-256 is
`473b280aebdd3992f3f95e669bc3fafb7cbddb55e6ff9bc5180a3b5476a098e0`.
The archived correctness run used Go 1.25.2 on Darwin arm64 with
GOMAXPROCS=1, GOGC=100 and GOMEMLIMIT=3000MiB. The following Python
commands all passed, including B319 with the recorded binary passed
through `--binary`. The independent replay used the archived trusted
phases and did not generate fresh keys, execute Go, or time a run.

```sh
python3.12 -B -S -m experiments.stories_b317_ci_preserved_scales --verify
python3.12 -B -S -m experiments.stories_b318_ci_sized_square_prime --verify
python3.12 -B -S -m experiments.replay_b319_ci_n8192 --verify
```

[B317 frozen row](../batches/317-ci-preserved-scales-spec.md) ·
[B318 frozen sizing](../batches/318-ci-sized-square-prime-spec.md) ·
[B319 frozen profile](../batches/319-ci-n8192-native-spec.md) ·
[B319 native phase receipt](../../benchmarks/batch-319-ci-n8192-native-raw.json.gz) ·
[B319 incomplete attempt](../../benchmarks/batch-319-ci-n8192-native-preflight-incomplete.json) ·
[B316 comparison](batch-316-independent.md)
