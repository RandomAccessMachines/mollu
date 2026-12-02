//go:build darwin || linux

package quantized

import (
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	storiesBlockedEight         = "packed-blocked-eight"
	storiesStepRealBlockedEight = "complex-step-real-blocked-eight"
	storiesBlockedEightLevels   = 6
)

type storiesBlockedEightCoefficients struct {
	constant, linear, square, fourth, sixth, eighth float64
}

func storiesBlockedEightPower(t *testing.T, c []float64) storiesBlockedEightCoefficients {
	t.Helper()
	if len(c) != 9 || c[3] != 0 || c[5] != 0 || c[7] != 0 || c[8] == 0 {
		t.Fatal("blocked real gate requires an even degree-eight polynomial plus a linear term")
	}
	return storiesBlockedEightCoefficients{
		constant: c[0] - c[2] + c[4] - c[6] + c[8],
		linear:   c[1],
		square:   2*c[2] - 8*c[4] + 18*c[6] - 32*c[8],
		fourth:   8*c[4] - 48*c[6] + 160*c[8],
		sixth:    32*c[6] - 256*c[8],
		eighth:   128 * c[8],
	}
}

func (c storiesBlockedEightCoefficients) antiderivativeOddFactor() storiesBlockedEightCoefficients {
	return storiesBlockedEightCoefficients{
		constant: c.constant,
		square:   c.square / 3,
		fourth:   c.fourth / 5,
		sixth:    c.sixth / 7,
		eighth:   c.eighth / 9,
	}
}

func storiesBlockedEightGeometry(p ckks.Parameters, gateLevel int, gateScale rlwe.Scale,
	c storiesBlockedEightCoefficients) rlwe.Scale {
	q := p.Q()
	square := gateScale.Mul(gateScale).Div(rlwe.NewScale(q[gateLevel]))
	rawFourth := square.Mul(square)
	fourth := rawFourth.Div(rlwe.NewScale(q[gateLevel-1]))
	highAffine := rawFourth.Div(rlwe.NewScale(math.Abs(c.eighth))).Div(rlwe.NewScale(q[gateLevel-1]))
	gate := fourth.Mul(highAffine).Div(rlwe.NewScale(q[gateLevel-2]))
	return gate.Mul(gateScale).Div(rlwe.NewScale(q[gateLevel-3]))
}

// addStoriesAlignedTerm lifts a public coefficient to the accumulator's
// existing scale with a nearest-even integer multiply. The caller allocates
// scratch at the desired level to avoid copying inactive high limbs.
func (e *storiesFFNEvaluator) addStoriesAlignedTerm(t *testing.T, dst, src, scratch *rlwe.Ciphertext, a float64) {
	t.Helper()
	word := math.RoundToEven(a * dst.Scale.Div(src.Scale).Float64())
	if !storiesFinite(word) || math.Abs(word) >= 1<<53 {
		t.Fatal("blocked real coefficient is outside the exact binary64 integer range")
	}
	if word == 0 {
		return
	}
	checkSignedCKKSError(t, e.eval.Mul(src, int64(word), scratch))
	scratch.Scale = dst.Scale
	checkSignedCKKSError(t, e.eval.Add(dst, scratch, dst))
}

// activateBlockedEight evaluates v*(a0+a1*t+a2*S+a4*R+R*(a6*S+a8*R)),
// with S=t² and R=S². The a8 term sets the scale of a second branch
// directly from the unrescaled S². All other coefficients are injected into
// the higher pre-rescale scales using integer multipliers.
func (e *storiesFFNEvaluator) activateBlockedEight(t *testing.T, gate, multiplier *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	p := e.plan.params
	if gate.Level() < 4 || gate.Level() != multiplier.Level() || !gate.Scale.Equal(multiplier.Scale) ||
		p.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("blocked real gate requires matching input levels, scales and single-prime rescaling")
	}
	c := e.plan.blockedEight
	square, err := e.eval.MulRelinNew(gate, gate)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(square, square))
	rawFourth, err := e.eval.MulRelinNew(square, square)
	checkSignedCKKSError(t, err)
	fourth := ckks.NewCiphertext(p, 1, rawFourth.Level()-1)
	checkSignedCKKSError(t, e.eval.Rescale(rawFourth, fourth))

	// Preserve the original scale before applying the sign. Reporting
	// scale(rawFourth)/abs(a8) makes the decoded term a8*R.
	if c.eighth < 0 {
		checkSignedCKKSError(t, e.eval.Mul(rawFourth, int64(-1), rawFourth))
	}
	rawFourth.Scale = rawFourth.Scale.Div(rlwe.NewScale(math.Abs(c.eighth)))
	scratch := ckks.NewCiphertext(p, 1, rawFourth.Level())
	e.addStoriesAlignedTerm(t, rawFourth, square, scratch, c.sixth)
	checkSignedCKKSError(t, e.eval.Rescale(rawFourth, rawFourth))

	poly, err := e.eval.MulRelinNew(fourth, rawFourth)
	checkSignedCKKSError(t, err)
	scratch.Resize(1, poly.Level())
	e.addStoriesAlignedTerm(t, poly, gate, scratch, c.linear)
	e.addStoriesAlignedTerm(t, poly, square, scratch, c.square)
	e.addStoriesAlignedTerm(t, poly, fourth, scratch, c.fourth)
	checkSignedCKKSError(t, e.eval.Add(poly, c.constant, poly))
	checkSignedCKKSError(t, e.eval.Rescale(poly, poly))

	out, err := e.eval.MulRelinNew(poly, multiplier)
	checkSignedCKKSError(t, err)
	if e.plan.blockedEightTrailingSquare != 0 {
		// Integral's even term (a1/2)S shares the last rescale with
		// z times the odd factor. Its real constant cancels at projection.
		scratch.Resize(1, out.Level())
		e.addStoriesAlignedTerm(t, out, square, scratch, e.plan.blockedEightTrailingSquare)
	}
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	if out.Level() != gate.Level()-4 || !out.Scale.Equal(storiesBlockedEightGeometry(p, gate.Level(), gate.Scale, c)) {
		t.Fatal("blocked real gate disagrees with its exact level and scale geometry")
	}
	return out
}

func TestStoriesFFNCKKSBlockedEightSmall(t *testing.T) {
	f := storiesFFNFixture{
		W1: [][]float64{{0.25, -0.5}, {-0.125, 0.375}, {0.2, 0.1}},
		W3: [][]float64{{0.5, -0.125}, {0.75, 0.25}, {-0.3, 0.25}},
		W2: [][]float64{{0.25, 0.5, -0.5}, {-0.125, 0.1, 0.3}},
		Chebyshev: []float64{
			1.4691535395516446, 2.5, 1.1656385540404015, 0, -0.21597849830052665,
			0, 0.0632905863701912, 0, -0.024245900840526444,
		},
		Antiderivative: []float64{
			0.625, 0.8863342625314439, 0.625, 0.23026950872348803, 0,
			-0.027926908467071784, 0, 0.006252606229336976, 0, -0.001346994491140358,
		},
		GateScale: 5, ComplexStep: 1.0 / 64,
		Inputs: [][]float64{{0.5, 0.25}, {0.25, -1}, {-0.75, 0.5}},
		Splits: []string{"fixture", "fixture", "fixture"},
	}
	for _, row := range f.Inputs {
		gate, up := storiesMatVec(f.W1, row), storiesMatVec(f.W3, row)
		for i := range gate {
			gate[i] *= up[i] / (1 + math.Exp(-gate[i]))
		}
		f.Expected = append(f.Expected, storiesMatVec(f.W2, gate))
	}
	f.validate(t)
	base := storiesParameterChain(t, &f, 10, 34, 52)
	sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
	for _, arm := range []string{storiesBlockedEight, storiesStepRealBlockedEight} {
		t.Run(arm, func(t *testing.T) {
			plan := newStoriesFFNPlan(t, &f, base, 4, arm, false)
			if plan.params.MaxLevel() != 6 || plan.gatedLevel != 1 {
				t.Fatal("blocked activation uses extra modulus levels")
			}
			result := newStoriesFFNEvaluator(t, plan, sk).run(t, &f, []int{0, 1, 2})
			t.Logf("maximum backend residual %.9g", result.MaxBackendError)
		})
	}
}
