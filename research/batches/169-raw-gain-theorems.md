# B169 formal targets · raw scalar gain

Frozen 2026-12-03 KST on the pinned F40 ingress and independent
two-input divisibility witness. The statements generalize the
algebra used by the executable screen. They do not take any
claim about the model's real outputs or the CKKS comparison as
a theorem premise.

`Mollu.ProjectionIngress.scalar_image_capacity` takes a finite
distinct input set `X`, a finite output band `Y` over a field,
and polynomials `P,Q`. If each `x` satisfies `P(x)=y·Q(x)` for
some `y∈Y`, and each polynomial `P-C(y)·Q` in that band is
nonzero, then `|X| ≤ |Y|·max(deg P,deg Q)`. The scalar polynomial
case has `Q=1`. For the rational decode the oracle requires
`Q(x)≠0` and an opposite-sign accepted point to justify the
nonidentity for each `y`. Convert the bound to binary product
depth only under the existing scalar arithmetic circuit model.

`Mollu.ProjectionIngress.no_wrap_polynomial_gap` takes an
integer polynomial and any two integer inputs `a,b`. If the
evaluated code difference is strictly positive, it is at least
`b-a`. The witness orders `b>a`, requires intersecting neither
of the two different accepted code bands, and bounds their
entire separation below `b-a`. This excludes that signed
no-wrap interface at every polynomial degree. Genuine modular
wrap and arithmetic with intermediate rounding lie outside
the theorem's implementation premises.

[B169 executable discriminator](169-raw-bgv-gain.md)
