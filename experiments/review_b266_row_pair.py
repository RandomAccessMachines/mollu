"""Independent exact reconstructions of selected B266 claims."""

import argparse
from fractions import Fraction
from hashlib import sha256
import json
from math import gcd
from pathlib import Path


N = 4096
T = 142368408256513
Q, D = 281474976636929, 2305843009213489153
UNIT = 1 << 44
GATE = Fraction(1, 2000)


def exact_quantizer(rows, gain_bits, diff_bits, gain_clip=False, diff_clip=False, share=False):
    residual, prepared, model = [], [], []
    for row in rows:
        values = [Fraction(h*65536+l, 1 << 33) for h,l in zip(*row["gain"],strict=True)]
        exact_row, prepared_row, model_row = [], [], []
        for f, diffs in enumerate(row["differences"]):
            errors = [Fraction(d,1 << 13) for d in diffs]
            offset = Fraction(row["mean"][f],1 << 30)+Fraction(row["skip_f13"][f],1 << 13)
            p = sum(g*d for g,d in zip(values,errors,strict=True))+offset
            pp = Fraction(row["projection_target"][f])+Fraction(row["skip_target"][f])
            if gain_clip:
                g = [max(-Fraction(1,4),min(z,Fraction(1,4))) for z in values]
            else:
                g = values
            if diff_clip:
                d = [max(-Fraction(1,2),min(z,Fraction(1,2))) for z in errors]
            else:
                d = errors
            o = round(offset*(1 << (gain_bits+diff_bits))/(8 if share else 1))*(8 if share else 1)
            x = sum(round(a*(1<<gain_bits))*round(b*(1<<diff_bits)) for a,b in zip(g,d,strict=True)) + o
            exact_row.append(x)
            prepared_row.append(p)
            model_row.append(pp)
        residual.append(exact_row)
        prepared.append(prepared_row)
        model.append(model_row)
    scale = 1 << (gain_bits+diff_bits)
    observed = [[Fraction(x,scale) for x in row] for row in residual]
    energy = lambda row: (sum(x*x for x in row)-9+Fraction(2,3125))/7
    r = [max(abs(a-b) for xr,yr in zip(observed, ref,strict=True) for a,b in zip(xr,yr,strict=True)) for ref in (prepared,model)]
    e = [max(abs(energy(a)-energy(b)) for a,b in zip(observed,ref,strict=True)) for ref in (prepared,model)]
    return residual, {"signature":[gain_bits,diff_bits,gain_clip,diff_clip,share],"errors":[str(x) for x in r+e],
                      "passed":max(r+e)<=GATE and all(-1 < energy(a) < 1 for a in observed)}


def primitive(q):
    # For a 2-power order test exactly the half-power to distinguish primitive roots.
    for candidate in range(2,64):
        root = pow(candidate,(q-1)//(2*N),q)
        if pow(root,N,q)==q-1:
            return root
    raise ValueError("candidate interval did not contain a suitable root")


def dft(values, g, q):
    if len(values)==1:
        return values
    next_root = g*g%q
    a,b = dft(values[::2],next_root,q),dft(values[1::2],next_root,q)
    out, before, w = [], [], 1
    for x,y in zip(a,b,strict=True):
        p = y*w % q
        out.append((x+p)%q)
        before.append((x-p)%q)
        w = w*g%q
    return out+before


def negacyclic_interpolate(values, root, q):
    inverse = pow(root,-1,q)
    factor = pow(N,-1,q)
    coefficients = []
    for x in dft(values,inverse*inverse%q,q):
        coefficients.append(x*factor%q)
        factor = factor*inverse%q
    return coefficients


def eval_all(coefficients, root, q):
    w, values = 1,[]
    for x in coefficients:
        values.append(x*w%q)
        w = w*root%q
    return dft(values,root*root%q,q)


def centered(x,q):
    t = x%q
    return t-q if 2*t>q else t


def horner(f,x,q):
    total = 0
    for a in reversed(f):
        total = (total*x+a)%q
    return total


def late_drop(residual):
    positions = [((s*pow(5,j,2*N))%(2*N)-1)//2 for s in (1,-1) for j in range(N//2)]
    root = primitive(T)
    values = [0]*N
    for i,j in enumerate(positions):
        values[j] = residual[i%32][i//32%64]
    coeffs = [centered(a,T) for a in negacyclic_interpolate(values,root,T)]
    for i in (0,1,31,33,1023,2048,4095):
        assert horner(coeffs,pow(root,2*positions[i]+1,T),T)==values[positions[i]]%T

    # Two-limb modular squares and exact CRT, separate from Kronecker multiplication.
    squares = []
    for mod in (Q,D):
        r = primitive(mod)
        squares.append(negacyclic_interpolate([x*x%mod for x in eval_all(coeffs,r,mod)],r,mod))
    modulus = Q*D
    assert 2*N*max(map(abs,coeffs))**2 < modulus
    inv = pow(Q,-1,D)
    square = [centered(a+Q*((b-a)*inv%D),modulus) for a,b in zip(*squares,strict=True)]
    t_inv = pow(T,-1,modulus)
    raw_high = [x*t_inv%modulus for x in square]
    quotient = []
    for x,h in zip(square,raw_high,strict=True):
        # Normalized high phase x = t*h modulo qd. The d reduction is centered first.
        rounded = round(Fraction(h,D))
        rem = h-rounded*D
        assert 2*abs(rem)<D and (x-T*rem)%D==0
        u = (x-T*rem)//D
        assert (u-T*rounded)%Q==0
        quotient.append(u)

    # Direct six-bit rotation closure rather than the six-stage recurrence.
    fold = [0]*N
    for j in range(64):
        a = pow(5,j*32,2*N)
        for k,v in enumerate(quotient):
            d,i = divmod(a*k,N)
            fold[i] += -v if d%2 else v
    wrapped = [centered(x,Q) for x in fold]
    late = eval_all(wrapped,root,T)
    observed = [late[j]*D%T for j in positions]
    expected = [sum(x*x for x in residual[i%32])%T for i in range(N)]
    return {"first":[observed[0],expected[0]],"wrong_slots":sum(x!=y for x,y in zip(observed,expected,strict=True)),
            "wrapped_coefficients":sum(x!=y for x,y in zip(fold,wrapped,strict=True)),"root":root}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fixture",type=Path)
    parser.add_argument("model",type=Path)
    args=parser.parse_args()
    fixture, b170 = args.fixture.read_bytes(),args.model.read_bytes()
    assert sha256(fixture).hexdigest()=="17729e06b0fc164037f0d033f07269fa5da5287dc998b679e1f3f917b68b8dc0"
    assert sha256(b170).hexdigest()=="70be323f1dfa606ff906491ae228bd5b3923b066fea0043fa0f8a3f8dd2c2a9e"
    rows, models = json.loads(fixture)["rows"],json.loads(b170)["pairs"]
    assert [p["tokens"] for p in rows]==[p["tokens"] for p in models]
    rs, result = exact_quantizer(rows,10,12)
    assert result["passed"]
    cases = [result]
    for c in [(9,12),(10,11),(9,13),(10,12,True,False),(10,12,False,True),
              (10,12,True,True),(10,12,False,False,True)]:
        _,case = exact_quantizer(rows,*c)
        cases.append(case)

    energies = [sum(x*x for x in row) for row in rs]
    lo,hi = min(energies),max(energies)
    least_signed_radius = (hi-lo+1)//2
    choices = [(hi+lo)//2,(hi+lo+1)//2]
    assert all(max(abs(x-a) for x in energies)==least_signed_radius for a in choices)
    chart = [(Fraction(r["model_energy"])-Fraction(9,64))/Fraction(7,64) for r in models]
    lower = (max(chart)-min(chart)-2*GATE)*7*UNIT
    minimum_width = 1+(lower.numerator+lower.denominator-1)//lower.denominator
    out = {"selected_energies":[lo,hi],"interval_width":hi-lo+1,"integer_minimax_width":2*least_signed_radius+1,
           "integer_minimax_anchors":choices,"gcd_of_differences":gcd(*(x-lo for x in energies)),
           "same_unit_model_span_minimum_width":minimum_width,"spot_profiles":cases,"late_drop":late_drop(rs)}
    print(json.dumps(out,indent=2,sort_keys=True,allow_nan=False))


if __name__=="__main__":
    main()
