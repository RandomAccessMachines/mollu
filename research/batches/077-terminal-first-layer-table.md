# Batch 077 coefficient lookup for a terminal first-layer result

Freeze the terminal comparison after the exploratory equality
screen and before the reviewed replay. The client knows one private
token ID `u` and encrypts the coefficient monomial `X^u`. The table
comes from the public Stories260K checkpoint. Entry `(k,u)` is
the first layer's residual output feature `k`, rounded to integer
units of `2^-10`. At `N = dV` with `d = 64` and `V = 512`, set
`W[kV+V-1-u]` to that integer. In `X^u W mod (X^N+1)` the named
coefficient `kV+V-1` equals the selected value. A wrapped term
cannot reach these positions. Compare BGV to CKKS using exactly
this coefficient placement, one prepared plaintext product, and
terminal recovery of the same 64 signed integers at the client.
[Cheetah coefficient packing](https://eprint.iacr.org/2022/207) · [HELUT](https://proceedings.mlr.press/v235/kim24ab.html) · [IVE-PEL §1.4](https://arxiv.org/html/2606.03191v1#S1.SS4)

Let `M = ||W||∞` and `L = ||W||₁`. For fresh error coefficients
bounded by `E`, every convolution error has magnitude at most
`EL`. In unbatched BGV, `T >= 2M+1` and `q > 2(M+T*EL)`
suffice to decode the signed integer via the centered phase.
In coefficient CKKS, use `S = 2*EL+1` on `X^u` and encode the
raw integer weights at scale one. Signed nearest rounding is
exact and `q > 2(S*M+EL)` suffices. The two sufficient bounds
coincide at `T = 2M+1`, and the CKKS bound can be smaller for
backend-admitted values of `T`. Verify exact table placement on
all 512 tokens, prime compatibility, a bounded-error wrap witness,
and both native encrypted codecs at the common `q`. Measure
serialized bytes and count the shared online primitive. The
server performs two NTT-domain component products in either arm.
Performance measurements of two identical product kernels are
outside this decision. Confirm whether an expanded modulus or
packed wire width is required by either arm.

A secret-key holder can decrypt the whole translated table and
undo the monomial. Even the output mask component is the input
mask multiplied by `W`. If the mask is a unit in the public
ring, division recovers `W`. This is a public-table, honest-input
terminal experiment. Projection to the designated coefficients
does not preserve general products, so a successive encrypted
consumer requires a separate layout conversion or new representation.
Ordinary ciphertext security relies on the relevant RLWE assumption.
The finite decoder check leaves query validity and malicious-client
protocols open. If the table may reside on the client, sending it once
is the smaller public-table baseline.

## Decision

The quantized table contains 32,768 words. All 512 placements and
inverse translations passed exactly. On the Apple M1 Max, a separate
pinned C forward pass evaluated each public token in both orders and
gave bit-identical rows after reordering. Relative to those rows the
binary64-derived table has a maximum coordinate error of `0.0004887581`
and a maximum token-relative error of `0.10154%`. The raw quantized
table occupies 65,536 bytes. [Numerical and integer receipt](../../benchmarks/batch-077-terminal-table.json)

The table gives `M = 5516`, `L = 28,577,614`, and the explicit sampler
support bound `E = 19`. The CKKS integer input scale is `1,085,949,333`.
At level zero the pinned unbatched BGV decoder processes the full
ciphertext-ring buffer even when `RingT` has degree eight. The common
prime is `12,007,342,276,609` with `T = 11,057`. The CKKS sufficient
bound admits the smaller prime `11,981,279,526,913`. Both have 44-bit
width. The respective strict modulus bounds are `12,007,341,774,956`
and `11,981,278,990,988`. The ideal centered BGV lift with `T = 11,033`
has the latter bound as well. [Pinned unbatched decoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/bgv/encoder.go#L413-L519) · [Pinned error sampler](https://github.com/tuneinsight/lattigo/blob/v6.2.0/ring/sampler_gaussian.go#L157-L174)

At the smaller prime the native BGV wrap witness uses token 69,
feature 51, and an error vector in `{−19, 0, 19}`. The signed
convolution error is `−542,974,666`. The native decoder returns
`2090` for the correct word `−5516`. The integer replay also
checks the ideal BGV and CKKS decoders on the witness. This is a
bounded-error counterexample with an exact pre-decoding phase.

On Darwin ARM64, Go 1.25.2 and Lattigo v6.2.0, both common-prime
arms and the smaller-prime CKKS arm passed 12 fresh encryptions
each. Every selected word agreed with both direct and stock native
decoding after serializing and deserializing both packets. Each
request and response occupies 524,606 bytes. The packed 44-bit
coefficient model gives 720,896 bytes round trip before metadata.
Two online component products and zero evaluation keys apply to
both arms. Close the proposed BGV cost advantage for this terminal
packing and output contract. [Encrypted receipt](../../benchmarks/batch-077-terminal-table-encrypted.json)

The server's view is a fresh fixed-shape RLWE encryption of either
challenge monomial under the matching sampler and public parameters.
For the semi-honest public-table game, evaluation is deterministic
postprocessing and sends no extra key. A receiver with a decryption
key can recover the complete table. If it also knows its input
mask `a`, the output mask `aW` suffices whenever `a` is a unit.
Uniform `a` is a unit with probability `(1−1/q)^N` at the split
prime. The graph ends before any encrypted successor. In particular,
projection onto multiples of 512 kills both `X` and `X^511`, while
their product survives at `X^512`. A private or composable variant
needs a charged conversion and a new leakage analysis.

## Reproduction

Run with the pinned checkpoint and the [Batch 054 fixture](../decisions/batch-054.md#replay).
The encrypted receipt records fresh sampler draws and can vary in
residual maxima. The exact table and witness reproduce on the
recorded numerical environment.

~~~sh
mkdir -p .check/b077
out=$(mktemp -d "$PWD/.check/b077/replay.XXXXXXXX")
curl -fsSL https://raw.githubusercontent.com/karpathy/llama2.c/350e04fe35433e6d2941dce5a1f53308f87058eb/run.c \
  -o "$out/run.c"
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  python3 -m experiments.stories_terminal_table \
  --checkpoint ../prune-fhe/build/session-v2/assets/stories260K.bin \
  --fixture .check/b054/encrypted-fixture.json --c-source "$out/run.c" \
  --table-out "$out/table.i16le" > "$out/screen.json"
(cd experiments/quantized && GOMAXPROCS=1 \
  MOLLU_TERMINAL_TABLE_MANIFEST="$out/screen.json" \
  MOLLU_TERMINAL_TABLE_WORDS="$out/table.i16le" \
  MOLLU_TERMINAL_TABLE_RECEIPT="$out/encrypted.json" \
  go test -mod=readonly -count=1 -p=1 -run '^TestBatch077TerminalTable(Toy)?$' -v)
~~~
