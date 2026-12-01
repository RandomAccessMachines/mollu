package refresh

import (
	"math"
	"math/big"
	"math/cmplx"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const (
	wrapCenterBound = 15
	// The local polynomial grid and trace coverage share these public bounds.
	localRadius = 1.0 / 128
	gridSteps   = 1024
)

type clearMod1 struct {
	coeffs []complex128
	shift  float64
	angle  int
	amp    float64
	k      float64
	qDiff  float64
}

func newClearMod1(mode sparseMode) clearMod1 {
	p := mode.eval.Parameters
	result := clearMod1{angle: p.DoubleAngle, amp: p.Sqrt2Pi, k: p.K, qDiff: p.QDiff}
	if p.Mod1Type != mod1.SinContinuous {
		result.shift = -1 / (4 * p.K)
	}
	result.coeffs = make([]complex128, len(p.Mod1Poly.Coeffs))
	for i, coeff := range p.Mod1Poly.Coeffs {
		if coeff != nil {
			result.coeffs[i] = coeff.Complex128()
		}
	}
	return result
}

func (m clearMod1) proxy(z complex128) complex128 {
	x := z + complex(m.shift, 0)
	// Clenshaw recurrence in the already-normalized Chebyshev variable.
	var b1, b2 complex128
	for i := len(m.coeffs) - 1; i > 0; i-- {
		b1, b2 = 2*x*b1-b2+m.coeffs[i], b1
	}
	result := x*b1 - b2 + m.coeffs[0]
	amp := m.amp
	for range m.angle {
		amp *= amp
		result = 2*result*result - complex(amp, 0)
	}
	return result
}

func (m clearMod1) ideal(z complex128) complex128 {
	t := complex(m.k, 0) * z
	// The integer translate is chosen by the real coordinate. Imaginary
	// disturbance remains on this local affine branch of the ideal map.
	return complex(m.qDiff, 0) * (t - complex(math.Round(real(t)), 0))
}

type gridScreen struct {
	WrapBound     int        `json:"max_wrap_center"`
	Radius        float64    `json:"real_residue_radius"`
	Subinterval   int        `json:"subintervals_per_center"`
	Samples       int        `json:"samples"`
	MaxError      float64    `json:"max_sampled_proxy_error"`
	SampleZ       float64    `json:"normalized_input_of_max_sample"`
	ExactAtSample [2]float64 `json:"exact_error_enclosure_at_reported_sample"`
}

func (m clearMod1) gridScreen(mode sparseMode) gridScreen {
	screen := gridScreen{WrapBound: wrapCenterBound, Radius: localRadius, Subinterval: gridSteps}
	for i := -wrapCenterBound; i <= wrapCenterBound; i++ {
		for j := range gridSteps + 1 {
			r := localRadius * (2*float64(j)/gridSteps - 1)
			z := complex((float64(i)+r)/m.k, 0)
			err := cmplx.Abs(m.proxy(z) - m.ideal(z))
			if err > screen.MaxError {
				screen.MaxError, screen.SampleZ = err, real(z)
			}
			screen.Samples++
		}
	}
	screen.ExactAtSample = m.exactAtSample(mode, screen.SampleZ)
	return screen
}

// Lift the pinned implementation's finite polynomial coefficients and offsets
// to exact rationals at a dyadic real grid point. The angle offset constants
// are those rounded by the real evaluator. This encloses one point, not the grid.
func (m clearMod1) exactAtSample(mode sparseMode, z float64) [2]float64 {
	coeffs := mode.eval.Parameters.Mod1Poly.Coeffs
	x := new(big.Rat).Add(new(big.Rat).SetFloat64(z), new(big.Rat).SetFloat64(m.shift))
	two := big.NewRat(2, 1)
	twox := new(big.Rat).Mul(x, two)
	b1, b2 := new(big.Rat), new(big.Rat)
	for i := len(coeffs) - 1; i > 0; i-- {
		value := new(big.Rat).Sub(new(big.Rat).Mul(twox, b1), b2)
		if c := coeffs[i]; c != nil {
			r, _ := c[0].Rat(nil)
			value.Add(value, r)
		}
		b1, b2 = value, b1
	}
	value := new(big.Rat).Sub(new(big.Rat).Mul(x, b1), b2)
	if c := coeffs[0]; c != nil {
		r, _ := c[0].Rat(nil)
		value.Add(value, r)
	}
	amp := m.amp
	for range m.angle {
		amp *= amp
		value.Mul(value, value).Mul(value, two).Sub(value, new(big.Rat).SetFloat64(amp))
	}
	t := new(big.Rat).SetFloat64(m.k * z)
	t.Sub(t, new(big.Rat).SetFloat64(math.Round(m.k*z))).Mul(t, new(big.Rat).SetFloat64(m.qDiff))
	value.Sub(value, t).Abs(value)
	approx, _ := value.Float64()
	return [2]float64{math.Nextafter(approx, math.Inf(-1)), math.Nextafter(approx, math.Inf(1))}
}

type sparseCalibration struct {
	InputError       float64 `json:"input_encoding_noise_after_projection"`
	LiftError        float64 `json:"lift_scale_and_prefix_error_after_projection"`
	ProxyError       float64 `json:"proxy_error_normalized"`
	CipherError      float64 `json:"encrypted_eval_error_normalized"`
	ProxyOutputError float64 `json:"proxy_error_after_suffix"`
	EvalOutputError  float64 `json:"encrypted_eval_error_after_suffix"`
	TailError        float64 `json:"encrypted_suffix_error"`
	Triangle         float64 `json:"sum_of_observed_output_term_norms"`
	TotalError       float64 `json:"absolute_output_error"`
	MaxWrap          float64 `json:"observed_abs_wrap_center_max"`
	MaxFraction      float64 `json:"observed_abs_real_residue_max"`
	MaxImag          float64 `json:"observed_abs_imaginary_disturbance_max"`
}

func (f *sparseRefresh) clearOutput(shape sparseShape, v []complex128, scale float64) []complex128 {
	for _, stage := range f.clearStC {
		v = clearApply(stage, v)
	}
	v = clearApply(shape.app, v[:sparseSlots])
	for i := range v {
		v[i] *= complex(scale, 0)
	}
	return v
}

func (f *sparseRefresh) calibrate(in, prefix, reduced, out *rlwe.Ciphertext, x []complex128, shape sparseShape, mode sparseMode) (sparseCalibration, error) {
	var r sparseCalibration
	scale := mode.eval.Parameters.ScalingFactor()
	before, err := f.decode(prefix, sparseLogSlots+1, scale)
	if err != nil {
		return r, err
	}
	after, err := f.decode(reduced, sparseLogSlots+1, scale)
	if err != nil {
		return r, err
	}
	input, err := f.decode(in, sparseLogSlots, in.Scale)
	if err != nil {
		return r, err
	}
	got, err := f.decode(out, sparseLogSlots, out.Scale)
	if err != nil {
		return r, err
	}
	m := newClearMod1(mode)
	ideal, proxy := make([]complex128, wideSlots), make([]complex128, wideSlots)
	for i, zi := range before {
		ideal[i], proxy[i] = m.ideal(zi), m.proxy(zi)
		rt := m.k * real(zi)
		rtInt := math.Round(rt)
		r.MaxWrap = max(r.MaxWrap, math.Abs(rtInt))
		r.MaxFraction = max(r.MaxFraction, math.Abs(rt-rtInt))
		r.MaxImag = max(r.MaxImag, math.Abs(m.k*imag(zi)))
	}
	// EvalMod retags its numerical scale before StC. Account for the
	// corresponding unit conversion in the plaintext suffix model.
	gain := scale.Div(f.residual.DefaultScale()).Float64()
	intent, projected := clearApply(shape.app, x), clearApply(shape.app, input)
	idealOutput := f.clearOutput(shape, ideal, gain)
	proxyOutput := f.clearOutput(shape, proxy, gain)
	evalOutput := f.clearOutput(shape, after, gain)
	r.InputError = maxError(projected, intent)
	r.LiftError = maxError(idealOutput, projected)
	r.ProxyError = maxError(proxy, ideal)
	r.CipherError = maxError(after, proxy)
	r.ProxyOutputError = maxError(proxyOutput, idealOutput)
	r.EvalOutputError = maxError(evalOutput, proxyOutput)
	r.TailError = maxError(got, evalOutput)
	r.TotalError = maxError(got, intent)
	r.Triangle = r.InputError + r.LiftError + r.ProxyOutputError + r.EvalOutputError + r.TailError
	return r, nil
}
