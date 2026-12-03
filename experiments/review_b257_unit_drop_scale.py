"""Recheck B257 using a different inverse butterfly and whole-integer square."""

import argparse
from fractions import Fraction
from hashlib import sha256
from math import prod
from pathlib import Path

from experiments.execution_provenance import require, strict_json
from experiments.stories_b219_small_field_receiver import fixture_bytes


N, M, QUERIES, FEATURES = 16384, 4096, 32, 64
BENCH = Path(__file__).resolve().parents[1]/"benchmarks"


def rne(x, s):
    q, r = divmod(x, 1 << s)
    return q + (2*r > 1 << s or (2*r == 1 << s and q%2 != 0))


def center(x, m):
    return (x+m//2)%m-m//2


def energy_coordinate(word):
    return (Fraction(word,1 << 44)+Fraction(64,100000))/7


def invert(table, root, t):
    # Bit reversal is applied to the inputs, followed by increasing spans.
    bits = M.bit_length()-1
    a = [table[int(f"{k:0{bits}b}"[::-1],2)] for k in range(M)]
    for b in range(1,bits+1):
        span = 1 << b
        h = span//2
        powers = [pow(root,-2*k*(M//span),t) for k in range(h)]
        for start in range(0,M,span):
            for j,w in enumerate(powers,start):
                u,v = a[j], w*a[j+h]
                a[j],a[j+h] = (u+v)%t,(u-v)%t
    inv = pow(M,-1,t)
    return [center(y*inv*pow(root,-k,t),t) for k,y in enumerate(a)]


def square(a):
    bound = len(a)*max(map(abs,a))**2
    bits = (2*bound).bit_length()
    base = 1 << bits
    z = 0
    for value in reversed(a):
        z = (z << bits)+value
    z *= z
    linear = []
    for _ in range(2*len(a)-1):
        coefficient = center(z,base)
        require(abs(coefficient) <= bound,"balanced convolution digit outside its bound")
        linear.append(coefficient)
        z = (z-coefficient) >> bits
    require(z == 0,"balanced convolution has unconsumed digits")
    linear.append(0)
    return [x-y for x,y in zip(linear[:M],linear[M:],strict=True)]


def fields_test(row, residual, target):
    t = row["field"]
    q0,d = row["q"]
    require(t <= q0 and all(p%(2*N) == 1 for p in (t,q0,d)) and (d%t)*pow(d,-1,t)%t == 1,"incompatible native basis")
    require(row["candidate_input_scales_gain_difference_mean"] == [d%t,1,d%t],"invalid pre-encoding scale")
    root = next(pow(g,(t-1)//(2*M),t) for g in range(2,t) if pow(g,(t-1)//2,t) == t-1)
    root = pow(root,3,t)
    require(pow(root,M,t) == t-1,"independent root has wrong order")
    results = []
    for scale, label in ((pow(d,-1,t),"b250_unit_input_scales"),(1,"unit_after_drop")):
        samples = [None]*M
        counts = [0]*M
        for j in range(N//2):
            e = pow(5,j,2*N)
            v = scale*residual[j%QUERIES][j//QUERIES%FEATURES]%t
            for signed in (e,-e):
                index = ((signed%(2*M))-1)//2
                require(samples[index] in (None,v),"full ring repetitions disagree on a subring slot")
                samples[index] = v
                counts[index] += 1
        require(set(counts) == {4},"incorrect full-ring occupancy of the subring")
        raw = [FEATURES*x for x in square(invert(samples,root,t))[::FEATURES]]
        raw[0] -= center(9*(scale << 22)**2,t)
        decoded = [center(x,q0) for x in raw]
        carries = [(a-b)//q0 for a,b in zip(raw,decoded,strict=True)]
        expected = [scale*scale*x%t for x in target]
        def values(coefficients):
            return [sum(a*pow(root,FEATURES*j*pow(5,q,2*M),t) for j,a in enumerate(coefficients))%t
                    for q in range(QUERIES)]
        unwrapped, actual, carry = (values(array) for array in (raw,decoded,carries))
        require(unwrapped == expected and all((x-q0*k)%t == y for x,y,k in zip(expected,actual,carry,strict=True)),
                "phase carry does not explain the residue change")
        observed = row[label]
        require((observed["after_drop_scale"],observed["square_scale"]) == (scale,scale**2%t) and
                observed["first_wrong_query"] == {"tokens":[259,421],"expected":expected[0],"actual":actual[0]} and
                observed["maximum_unwrapped_coefficient"] == max(map(abs,raw)) and
                observed["wrapped_energy_coefficients"] == sum(k != 0 for k in carries) == 63 and
                sum(x != y for x,y in zip(expected,actual,strict=True)) == observed["wrong_query_field_energies"] == 32,
                "independent phase result disagrees with the archived witness")
        if label == "unit_after_drop":
            print(f"Unit field {t}: first {expected[0]} → {actual[0]}, carry evaluation {carry[0]} mod t")
        results.append([(x*pow(scale*scale,-1,t))%t for x in actual])
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--receipt",type=Path,default=BENCH/"batch-257-unit-drop-scale.json")
    raw = strict_json(parser.parse_args().receipt.read_bytes())
    f = fixture_bytes()
    require(sha256(f).hexdigest() == raw["prepared_fixture_sha256"],"fixture fingerprint differs")
    for filename in ("batch-170-residual-rms-fixture.json","batch-250-split-rms-energy.json"):
        require(sha256((BENCH/filename).read_bytes()).hexdigest() == raw["source_sha256"]["benchmarks/"+filename],
                "bound input archive differs")
    reference = strict_json((BENCH/"batch-170-residual-rms-fixture.json").read_bytes())["pairs"]
    residual, targets, prepared, model = [],[],[],[]
    residual_peaks = [Fraction(0),Fraction(0)]
    for row,m in zip(strict_json(f)["rows"],reference,strict=True):
        require(row["tokens"] == m["tokens"],"query roster differs")
        gs = [65536*x+y for x,y in zip(*row["gain"],strict=True)]
        fs,p = [],[]
        for i,v in enumerate(row["differences"]):
            skip = row["mean"][i]+131072*row["skip_f13"][i]
            fs.append(sum(rne(g,23)*rne(x,1) for g,x in zip(gs,v,strict=True))+8*rne(skip,11))
            p.append(Fraction(65536*skip+sum(g*x for g,x in zip(gs,v,strict=True)),1 << 46))
            value = Fraction(fs[-1],1 << 22)
            orig = Fraction(row["projection_target"][i])+Fraction(row["skip_target"][i])
            residual_peaks = [max(old,abs(value-want)) for old,want in zip(residual_peaks,(p[-1],orig),strict=True)]
        residual.append(fs)
        targets.append(sum(x*x for x in fs)-(9 << 44))
        prepared.append((sum(x*x for x in p)-9+Fraction(64,100000))/7)
        model.append((64*Fraction(m["model_energy"])-9)/7)
    ideal = list(map(energy_coordinate,targets))
    ideal_errors = [max(abs(x-y) for x,y in zip(ideal,v,strict=True)) for v in (prepared,model)]
    require(all(-1 < v < 1 for v in ideal) and max(residual_peaks+ideal_errors) <= Fraction(1,2000) and
            list(map(str,residual_peaks)) == raw["prepared_accuracy"]["max_residual_error_prepared_original"] and
            list(map(str,ideal_errors)) == raw["prepared_accuracy"]["ideal_energy"]["max_energy_error_prepared_original"],
            "ideal quantizer receipt disagrees")
    # Each monomial whose degree has valuation r < 6 changes sign under
    # the public shift generated by 5^(32*2^(5-r)); the group sum vanishes.
    for r in range(6):
        require((pow(5,32*(2**(5-r)),2*M)-1)*(2**r)%(2*M) == M,"missing trace cancellation")
    require((pow(5,32,2*M)-1)*FEATURES%(2*M) == 0,"fixed trace degree differs")
    replies = {r["field"]:fields_test(r,residual,targets) for r in raw["fields"]}
    for mode in raw["trusted_releases"]:
        fs = mode["fields"]
        n = prod(fs)
        require(all(2*abs(e)<n for e in targets),"exact energy lacks CRT capacity")
        basis = [n//t*pow(n//t,-1,t) for t in fs]
        for i,label in enumerate(("b250_original_scale","unit_after_drop")):
            words = [center(sum(a*b for a,b in zip(v,basis,strict=True)),n)
                     for v in zip(*(replies[t][i] for t in fs),strict=True)]
            read = list(map(energy_coordinate,words))
            error = [max(abs(x-a),abs(x-b)) for x,a,b in zip(read,prepared,model,strict=True)]
            obs = mode[label]
            require(sum(err > Fraction(1,2000) or not -1 < x < 1 for err,x in zip(error,read,strict=True)) == obs["failed_query_count"] == 32 and
                    sum(not -1 < x < 1 for x in read) == obs["outside_chart_count"] == 0 and
                    [str(max(abs(x-y) for x,y in zip(read,v,strict=True))) for v in (prepared,model)] == obs["max_energy_error_prepared_original"],
                    "trusted signed CRT accuracy receipt disagrees")
    print("Independent subring coefficients, all readouts and both signed CRT gates match")


if __name__ == "__main__":
    main()
