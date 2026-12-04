"""Independent Decimal spot checks for the frozen fused RMS fit."""
from decimal import Decimal as D, getcontext
from fractions import Fraction as F
import json
from pathlib import Path
import sys

getcontext().prec = 75
root = Path(sys.argv[1])/'benchmarks'
report = json.loads((root/'batch-272-fused-inverse.json').read_bytes())
stock = json.loads((root/'batch-268-stock-refresh-screen-raw.json').read_bytes())['profiles'][47]
value = lambda text: D(F(text).numerator) / D(F(text).denominator)
atan = lambda x: sum(((-1)**k*x**(2*k+1)/D(2*k+1) for k in range(58)), D(0))
pi = 16*atan(D(1)/5) - 4*atan(D(1)/239)
a = value(report['ideal_scalar_contract']['a'])

def asin(s):
    term = total = s
    for k in range(1, 180):
        term *= s*s*D((2*k-1)**2)/D(2*k*(2*k+1))
        total += term
    return total

def cheb(c, x):
    p0, p1 = D(1), x
    total = c[0] + c[1]*p1
    for k in range(2, len(c)):
        p0, p1 = p1, 2*x*p1-p0
        total += c[k]*p1
    return total

def horner(c, x):
    z = D(0)
    for coefficient in c[::-1]:
        z = z*x + coefficient
    return z

def h(s):
    return 8/(9+7*asin(s)/(2*pi*a)).sqrt()

cosine = [value(v) for v in stock['cos_exact_dyadic']]
for fit in report['fits']:
    p = [D(z)/2**40 for z in fit['quantized_monomial_numerators_in_2^-40']]
    s = value(fit['fit_grid_witness_s'])
    fit_error = abs(horner(p, s) - h(s))
    assert value(fit['fit_grid_witness_lower'])-D('1e-65') <= fit_error <= value(fit['fit_grid_error_upper'])+D('1e-65')
    max_full = D(0)
    for carry in (-16, -11, -4, 0, 9, 16):
        for e in (-1, D('-.999'), D('-.9'), 0, 1):
            x = cheb(cosine, (carry+a*e-D(1)/4)/18)
            for _ in range(3):
                x = 2*x*x-1
            err = abs(horner(p, x) - 8/(9+7*D(e)).sqrt())
            max_full = max(max_full, err)
    assert max_full <= value(fit['model_uniform_error_upper'])
    print(fit['degree'], f'{fit_error:.12E}', f'{max_full:.12E}')
s = value('41/64')
den = 9 + 7*asin(-s)/(2*pi*a)
g1 = 7/(2*pi*a*(1-s*s).sqrt())
g2 = 7*s/(2*pi*a*((1-s*s).sqrt()**3))
deriv = 4*g1/(den*den.sqrt())
d2 = 6*g1*g1/(den*den*den.sqrt()) + 4*g2/(den*den.sqrt())
assert deriv <= value(report['inverse_sine_derivative_upper']) and d2 <= value(report['inverse_sine_d2_upper'])
print(f'{deriv:.12E}', f'{d2:.12E}')
