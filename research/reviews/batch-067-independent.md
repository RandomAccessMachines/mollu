# Batch 067 independent review

The frozen rescale-then-fold schedule stopped at the first
output correspondence failure in the two-shard repeated-slot
control. The diagonal E′ arm completed both qualification
cohorts. Timing requires all layouts to qualify. The archived
result therefore supports a numerical stop decision for this
profile on the observed key draw.
[Qualification receipt](../../benchmarks/batch-067-single-query-qualification-failed.json) ·
[Failure log](../../benchmarks/batch-067-single-query-qualification-failure.txt)

## Orbit and conjugation

The pinned Standard CKKS encoder orders its roots by powers
of five. With N=16384, the subring Y=X^m has d=N/m and
d/2 complex coordinates, so the same output coordinate
recurs at slot offsets d/2 in the ambient orbit. The sum
over those offsets is m times the grade-zero projection
on coefficient input. Its expected shift set comes from
doubling from d/2 up to N/4. This gives six shifts beginning
at 128 for m=64 and five beginning at 256 for m=32.
The scale factor belongs in the public coefficient operands.
The repeated-slot control places only one explicit copy of
each summand in the orbit fiber and requires the full sum.
The revised manifest consequently uses the same unnormalized
rotation schedule for the two representations. The native
`Trace` routine includes a modular inverse in addition to the
rotate-and-add sum.
[Frozen geometry](../batches/067-single-query-trace-ffn.md) ·
[Pinned encoder](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/encoder.go) ·
[Pinned trace implementation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/inner_sum.go)

The monomial X^(N/2) evaluates to i in every ambient slot,
since every exponent 5^j is 1 modulo four. Under conjugation
X inverts and that monomial changes sign. For a compact input
z=x+i y, the public matrices W⁺=(W_L−iW_R)/2 and
W⁻=(W_L+iW_R)/2 give W⁺z+W⁻conj(z)=W_Lx+W_Ry.
The second coefficient operand encodes the conjugated columns,
each placed at X^(−i). Conjugating the completed coefficient
operand would instead put columns at X^i. The contraction
would then fail even though averaging commutes with conjugation.
Multiplying at the top level and rescaling before conjugation
keeps the early conjugation consumer at level five.
[Pinned conjugation](https://github.com/tuneinsight/lattigo/blob/v6.2.0/schemes/ckks/evaluator.go#L1206)

The coefficient operands use canonical embedding on the
degree-d ring and deterministic lift into the ambient ring.
Selecting the smaller decoding orbit changes the metadata.
Each ciphertext polynomial retains N coefficients per limb.
To test the projection's periodicity, decode a copy at the full orbit before checking
the repeated padded projection. Lattigo's sparse-tag decode
strides the polynomial coefficients. Using that diagnostic
alone could hide off-subring residuals. The release also
needs all 256 words tested after the output retag.

## Independent exact replay

This finite-ring oracle uses N=16 and prime modulus 97. It
checks 90 inputs across m=2,4,8, each against the coefficient
result and the positive orbit's repeated-slot result. It
checks the grade-zero selection on every monomial and
demonstrates failure when the whole negative bank is
conjugated. These checks concern exact ring identities.
CKKS rounding and observed costs have separate measurements.

~~~sh
python3 - <<'PY'
from itertools import product
from random import Random

q, n = 97, 16
root = next(a for a in range(2,q) if pow(a,n,q) == q-1)
roots = [pow(root,pow(5,i,2*n),q) for i in range(n//2)]
imag = pow(root,n//2,q)
assert imag**2 % q == q-1
assert all(pow(r,n//2,q) == imag for r in roots)

def add(*polys):
    return tuple(sum(cs) % q for cs in zip(*polys))

def scale(f,a):
    return tuple(a*c % q for c in f)

def poly(terms):
    out = [0]*n
    for e,c in terms:
        wrap,j = divmod(e,n)
        out[j] = (out[j] + (-c if wrap % 2 else c)) % q
    return tuple(out)

def mul(f,g):
    return poly((i+j,x*y) for i,x in enumerate(f) if x
                for j,y in enumerate(g) if y)

def auto(f,g):
    return poly(((i*g) % (2*n), c) for i,c in enumerate(f))

def fold(f,m):
    step = n//(2*m)
    while step < n//2:
        f = add(f,auto(f,pow(5,step,2*n)))
        step *= 2
    return f

def value(f,r):
    v = 0
    for c in reversed(f):
        v = (v*r+c) % q
    return v

unit = poly(((n//2,1),))
inv2 = pow(2,-1,q)
checks, wrong = 0, 0
for m,_ in product((2,4,8),range(30)):
    d = n//m
    width = d//2
    rng = Random(67+checks)
    x,y = ([rng.randrange(q) for _ in range(m)] for _ in range(2))
    left,right = ([poly((k*m,rng.randrange(q)) for k in range(d))
                   for _ in range(m)] for _ in range(2))
    c = poly(enumerate(x))
    z = add(c,poly((n//2+i,v) for i,v in enumerate(y)))

    def bank(cols):
        return poly((j-i,a*pow(m,-1,q)) for i,f in enumerate(cols)
                    for j,a in enumerate(f) if a)

    for k in range(n):
        e = poly(((k,1),))
        assert fold(e,m) == scale(e,m if k % m == 0 else 0)
    want_l = add(*(scale(f,a) for f,a in zip(left,x)))
    want = add(want_l,*(scale(f,a) for f,a in zip(right,y)))
    plus = [scale(add(l,scale(mul(unit,r),-1)),inv2)
            for l,r in zip(left,right)]
    minus = [scale(add(l,mul(unit,r)),inv2)
             for l,r in zip(left,right)]
    assert fold(mul(c,bank(left)),m) == want_l
    both = add(mul(z,bank(plus)),
               auto(mul(z,bank([auto(f,-1) for f in minus])),-1))
    assert fold(both,m) == want
    assert fold(auto(both,-1),m) == auto(want,-1)
    bad = add(mul(z,bank(plus)),auto(mul(z,auto(bank(minus),-1)),-1))
    wrong += fold(bad,m) != want
    for j,r in enumerate(roots):
        k = j % width
        v = sum((x[i]+imag*y[i])*value(plus[i],roots[k+i*width]) +
                (x[i]-imag*y[i])*value(minus[i],roots[k+i*width])
                for i in range(m))
        assert value(want,r) == v % q
    checks += 1
assert (checks,wrong) == (90,90)
PY
~~~

## Prior art and comparison scope

Cheetah §3.2 uses the opposing coefficient orders in selected
matrix-vector outputs and proceeds to an interactive protocol.
HELiKs §4.1–4.2 describes repeated client inputs, input-aligned
public operands and rotate-and-sum, and sometimes moves the
last sum to the shared clear output. nGraph-HE2 §3.1.2 pairs
two real values per complex slot for suitable linear layers.
The linear plus conjugate-linear decomposition is established
independently of encryption. This batch uses these mechanisms
with an encrypted activation and release under the same ambient
secret. Any security comparison requires a separate argument
for the published evaluation-key sets.
[Cheetah](https://eprint.iacr.org/2022/207.pdf#page=6) ·
[HELiKs](https://doi.org/10.1145/3576915.3623136) ·
[nGraph-HE2](https://eprint.iacr.org/2019/947.pdf#page=12) ·
[Linear/conjugate-linear decomposition](https://doi.org/10.1109/78.403373)

A coefficient arm and its matching slot arm have the same
online key identities, maximum levels, native request and
reply shapes and encrypted suffix. Faster input encoding
could reduce complete time while leaving key and wire counts
tied. The frozen joint gain criterion also requires a saving
in key or wire bytes. A compact schedule can save full nonlinear work
against a two-shard arm, whether it starts in slot or
coefficient representation. Compare against the fastest
qualifying tested slot control to separate these effects.

## Executed qualification

The Darwin ARM64 receipt uses Go 1.25.2 and Lattigo v6.2.0,
with GOMAXPROCS=1 and GOGC=100. It binds fixture SHA-256
`54c5272faa352aeb8701f6563689cc2c1ff9de67affacdf5eb8c77ea23c4c451`.
I hashed the retained executable and obtained its bound
SHA-256 `e178143d2b704b1ef708feefe485020fc58528f0d8787c85589450369d27db95`.
The receipt hash is
`f0e5c736c21bdad366edf5db12c1b289b7194792cfc0275c7783efc6fe322c35`.

E′ completed calibration rows 0–15 and held-out rows 256–271.
Its maximum full-orbit projection errors were 1.5585e-6
and 1.5926e-6 respectively. Maximum absolute output errors
were 1.8271e-5 and 2.0918e-5. The held-out aggregate and worst
original-model errors were 0.7175% and 3.5775%.

For the first failed repeated-slot row, the full-orbit gate
check returned before the nonlinear step. The per-word
output check then stopped at calibration row 5, logical slot
15, on a first offending absolute residual of 0.00050980541
against 0.0005. The code checks later words only if earlier
ones pass, so the value is one offending word. The partial
receipt contains only the provisioned bank size for that
arm. The remaining coefficient-trace and compact arms
were pending when the test stopped, and the timing blocks
are empty. Aggregate held-out model fidelity remains
unmeasured for the trace layouts in this batch.
[Qualification driver](../../experiments/quantized/stories_ffn_single_query_campaign_test.go) ·
[Per-word inference check](../../experiments/quantized/stories_ffn_single_query_test.go)

Each fold adds a noisy rotated copy of the current ciphertext.
At the fixed 2^34 projected scale the subsequent complex-step
readout also rescales imaginary error by 64. These mechanisms
can amplify error. The observed failing word cannot localize
which source dominates. Folding before dropping q6 is a new
schedule with level-six rotation consumers and a different
precision and cost test.

## Modeled resource check

I reconstructed the diagonal supports from the frozen W1,
W3 and W2 matrices and applied the pinned BSGS ratio.
The diagonal control uses 64 projection masks and 127 down
masks. The split maps retain two top public operands and
127 plus 107 down masks. The compact maps retain two
top operands and 127 down masks. The input-aligned pairs
share the same consumer identities within each shape.

| Layout | Galois keys by maximum level | Modeled key coefficients, bytes | Prepared coefficients, bytes |
| --- | --- | ---: | ---: |
| Diagonal E′ | 14 at 6, 9 at 1, 2 at 0 | 231,735,296 | 117,047,296 |
| Two-shard pair | 6 at 5, 23 at 1 | 113,246,208 | 93,847,552 |
| Compact pair | 6 at 5, 22 at 1, 2 at 0 | 112,721,920 | 51,773,440 |

The one-P decomposition gives 16N(L+1)(L+2) coefficient
bytes for maximum level L, with a distinct level-five
relinearization key in each plan. Identity is omitted
because the pinned evaluator copies on that automorphism.
The qualification serialized 231,756,414 bytes for E′ and
113,258,526 for repeated slots, including metadata. The
remaining sizes above are plan calculations. The compact
cap-five conjugation would be reused at level one. Sharing
one full-ring secret for comparisons does not imply joint
related-key security or normalize different key identities.
[Pinned automorphism](https://github.com/tuneinsight/lattigo/blob/v6.2.0/core/rlwe/evaluator_automorphism.go) ·
[Pinned BSGS support selection](https://github.com/tuneinsight/lattigo/blob/v6.2.0/circuits/common/lintrans/lintrans.go)
