//go:build darwin || linux

package quantized

import (
	"bytes"
	"math"
	"math/big"
	"math/bits"
	"math/cmplx"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	storiesPrefixRMSEpsilon = 1e-5
	storiesPrefixRMSDepth   = 6
	storiesPrefixPolyDegree = 10
)

type storiesPrefixNorm struct {
	Lower     float64   `json:"lower"`
	Upper     float64   `json:"upper"`
	Chebyshev []float64 `json:"chebyshev"`
}

type storiesPrefixRMS struct {
	scaleAdjustment rlwe.Scale
	shift           float64
	polynomial      bignum.Polynomial
}

type storiesFirstLayerPrefix struct {
	params                   ckks.Parameters
	dim                      ring.Dimensions
	width                    int
	outputLevel              int
	normalizationScaleFactor uint64
	matrix                   lintrans.LinearTransformation
	rms                      [2]storiesPrefixRMS
	keyLevels                map[uint64]int
	preparedCoeffBytes       uint64
	preparationNS            int64
}

func newStoriesFirstLayerPrefix(t *testing.T, params ckks.Parameters, dim ring.Dimensions,
	matrix [][]float64, norms [2]storiesPrefixNorm) *storiesFirstLayerPrefix {
	t.Helper()
	return newStoriesFirstLayerPrefixWithScaleFactor(t, params, dim, matrix, norms, 1)
}

func newStoriesFirstLayerPrefixWithScaleFactor(t *testing.T, params ckks.Parameters, dim ring.Dimensions,
	matrix [][]float64, norms [2]storiesPrefixNorm, factor uint64) *storiesFirstLayerPrefix {
	t.Helper()
	start := time.Now()
	width := len(matrix)
	if width < 2 || bits.OnesCount(uint(width)) != 1 || dim.Rows != 0 || dim.Cols < bits.TrailingZeros(uint(width)) ||
		dim.Cols > params.LogMaxDimensions().Cols || params.RingType() != ring.Standard ||
		params.LevelsConsumedPerRescaling() != 1 || params.PCount() != 1 || params.MaxLevel() < 2*storiesPrefixRMSDepth+1 {
		t.Fatal("invalid first-layer prefix parameters or period")
	}
	if bits.OnesCount64(factor) != 1 {
		t.Fatal("first-layer normalization scale factor must be a positive power of two")
	}
	p := &storiesFirstLayerPrefix{
		params: params, dim: dim, width: width, outputLevel: params.MaxLevel() - 2*storiesPrefixRMSDepth - 1,
		normalizationScaleFactor: factor, keyLevels: make(map[uint64]int),
	}
	for i, n := range norms {
		if !storiesFinite(n.Lower) || !storiesFinite(n.Upper) || n.Lower <= 0 || n.Upper <= n.Lower ||
			len(n.Chebyshev) != storiesPrefixPolyDegree+1 || n.Chebyshev[storiesPrefixPolyDegree] == 0 {
			t.Fatal("invalid first-layer inverse RMS domain or degree")
		}
		for _, coefficient := range n.Chebyshev {
			if !storiesFinite(coefficient) {
				t.Fatal("nonfinite first-layer inverse RMS coefficient")
			}
		}
		radius := (n.Upper - n.Lower) / 2
		center := n.Lower + radius
		p.rms[i] = storiesPrefixRMS{
			scaleAdjustment: rlwe.NewScale(float64(width) * radius),
			shift:           (storiesPrefixRMSEpsilon - center) / radius,
			polynomial:      bignum.NewPolynomial(bignum.Chebyshev, n.Chebyshev, [2]float64{-1, 1}),
		}
	}

	slots := 1 << dim.Cols
	diagonals := lintrans.Diagonals[complex128]{}
	for j, row := range matrix {
		if len(row) != width {
			t.Fatal("first-layer attention map must be square")
		}
		for i, weight := range row {
			if !storiesFinite(weight) {
				t.Fatal("nonfinite first-layer attention weight")
			}
			if weight == 0 {
				continue
			}
			offset := (i - j) & (width - 1)
			if diagonals[offset] == nil {
				diagonals[offset] = make([]complex128, slots)
			}
			for s := j; s < slots; s += width {
				diagonals[offset][s] = complex(weight, 0)
			}
		}
	}
	if len(diagonals) == 0 {
		t.Fatal("first-layer attention map has no nonzero diagonals")
	}
	prepare := &storiesFFNPlan{params: params, shape: storiesShape{dim: dim}, keyLevels: p.keyLevels}
	for shift := 1; shift < width; shift *= 2 {
		// The second RMS uses the same rotations on a smaller prefix.
		prepare.requireKey(params.GaloisElementForRotation(shift), params.MaxLevel()-1)
	}
	level := params.MaxLevel() - storiesPrefixRMSDepth
	attentionWeightScale := rlwe.NewScale(params.Q()[level]).Div(rlwe.NewScale(factor))
	p.matrix = prepare.prepare(t, ckks.NewEncoder(params), diagonals, level, attentionWeightScale)
	delete(p.keyLevels, 1)
	p.preparedCoeffBytes = prepare.preparedCoeffBytes
	p.preparationNS = time.Since(start).Nanoseconds()
	return p
}

// normalize uses one level for the square, four for the degree-ten inverse
// root and one for the product with the original vector. Its scalar coordinate
// uses the squared phase at scale S²/Q, then reinterprets the sum of one period
// at scale (S²/Q)·width·radius before adding the public offset.
func (p *storiesFirstLayerPrefix) normalize(t *testing.T, e *storiesFFNEvaluator, in *rlwe.Ciphertext,
	norm storiesPrefixRMS, energyStage string, observe func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	energy, err := e.eval.MulRelinNew(in, in)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(energy, energy))
	for shift := 1; shift < p.width; shift *= 2 {
		part, err := e.eval.RotateNew(energy, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, e.eval.Add(energy, part, energy))
	}
	energy.Scale = energy.Scale.Mul(norm.scaleAdjustment)
	checkSignedCKKSError(t, e.eval.Add(energy, norm.shift, energy))
	if observe != nil {
		observe(energyStage, energy)
	}

	inverseLevel := in.Level() - storiesPrefixRMSDepth + 1
	factor := rlwe.NewScale(p.normalizationScaleFactor)
	target := rlwe.NewScale(p.params.Q()[inverseLevel]).Mul(factor)
	// Moving scale from the next public map into the inverse root gives
	// its small high-degree coefficients more room in the integer lift.
	inverse, err := e.poly.Evaluate(energy, norm.polynomial, target)
	checkSignedCKKSError(t, err)
	if inverse.Level() != inverseLevel {
		t.Fatalf("degree-ten inverse RMS at level %d, expected %d", inverse.Level(), inverseLevel)
	}
	if !inverse.Scale.Equal(target) {
		// The native polynomial evaluator reconstructs its target through
		// several big.Float operations. Check that retagging only removes
		// bookkeeping roundoff before relying on exact later alignment.
		difference := new(big.Float).Sub(&inverse.Scale.Value, &target.Value)
		bound := new(big.Float).SetMantExp(&target.Value, -100)
		if difference.Abs(difference).Cmp(bound) > 0 {
			t.Fatalf("degree-ten inverse RMS scale %.40g, expected %.40g", &inverse.Scale.Value, &target.Value)
		}
		inverse.Scale = target
	}
	out, err := e.eval.MulRelinNew(in, inverse)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	if out.Level() != inverseLevel-1 || !out.Scale.Equal(p.params.DefaultScale().Mul(factor)) || out.LogDimensions != p.dim {
		t.Fatal("encrypted normalization has unexpected output level, scale or dimensions")
	}
	return out
}

// evaluate runs the single-token attention predecessor without decrypting or
// replacing its state. The matrix includes the first normalization weights.
// The second normalization weights are folded into the following W1 and W3.
// A nonnil observer reads borrowed checkpoints synchronously. The handoff
// has the default scale and values multiplied by the chosen scale factor.
// The following W1 and W3 are divided by the same public factor.
func (p *storiesFirstLayerPrefix) evaluate(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
	observe func(string, *rlwe.Ciphertext)) (normalized, residual *rlwe.Ciphertext) {
	t.Helper()
	if raw.MetaData == nil || raw.Degree() != 1 || raw.Level() != p.params.MaxLevel() || !raw.IsBatched ||
		!raw.IsNTT || raw.IsMontgomery || !raw.Scale.Equal(p.params.DefaultScale()) || raw.LogDimensions != p.dim {
		t.Fatal("invalid encrypted first-layer input representation")
	}
	attention := p.normalize(t, e, raw, p.rms[0], "attention_energy_coordinate", observe)
	if observe != nil {
		observe("attention_normalized", attention)
	}
	a, err := e.linear.EvaluateNew(attention, p.matrix)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(a, a))
	if a.Level() != p.outputLevel+storiesPrefixRMSDepth || !a.Scale.Equal(raw.Scale) || a.LogDimensions != p.dim {
		t.Fatal("attention map has unexpected residual alignment")
	}
	checkSignedCKKSError(t, e.eval.Add(a, raw, a))
	if observe != nil {
		observe("attention_residual", a)
	}
	normalized = p.normalize(t, e, a, p.rms[1], "ffn_energy_coordinate", observe)
	if observe != nil {
		observe("ffn_normalized", normalized)
	}
	normalized.Scale = p.params.DefaultScale()
	return normalized, a
}

func TestBatch075FirstLayerPrefix(t *testing.T) {
	logQ := make([]int, 20)
	logQ[0] = 47
	for i := 1; i < len(logQ); i++ {
		logQ[i] = 34
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 10, LogQ: logQ, LogP: []int{52}, LogDefaultScale: 34, RingType: ring.Standard,
	})
	checkSignedCKKSError(t, err)
	dim := ring.Dimensions{Cols: 8}
	const width = 64
	input := make([]float64, width)
	matrix := make([][]float64, width)
	for j := range width {
		input[j] = 0.2*math.Sin(float64(j+1)*1.13) + 0.4*math.Cos(float64(j+2)*0.31)
		matrix[j] = make([]float64, width)
		matrix[j][j] = 0.03
		matrix[j][(j+7)%width] = -0.015
		matrix[j][(j+43)%width] = 0.008
	}
	norms := [2]storiesPrefixNorm{{Lower: 0.03, Upper: 0.16}, {Lower: 0.06, Upper: 0.22}}
	for i, n := range norms {
		interval := bignum.Interval{A: *big.NewFloat(n.Lower), B: *big.NewFloat(n.Upper), Nodes: storiesPrefixPolyDegree}
		poly := bignum.ChebyshevApproximation(func(x float64) float64 { return 1 / math.Sqrt(x) }, interval)
		for _, c := range poly.Coeffs {
			norms[i].Chebyshev = append(norms[i].Chebyshev, real(c.Complex128()))
		}
	}
	p := newStoriesFirstLayerPrefix(t, params, dim, matrix, norms)
	// The first square is at the top level, above the FFN evaluator's usual relin cap.
	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	bank := rlwe.NewMemEvaluationKeySet(kgen.GenRelinearizationKeyNew(sk))
	for g, capLevel := range p.keyLevels {
		bank.GaloisKeys[g] = kgen.GenGaloisKeyNew(g, sk, rlwe.EvaluationKeyParameters{LevelQ: &capLevel})
	}
	eval := ckks.NewEvaluator(params, bank)
	e := &storiesFFNEvaluator{
		plan: &storiesFFNPlan{params: params}, eval: eval, enc: ckks.NewEncoder(params),
		linear: lintrans.NewEvaluator(eval), poly: polynomial.NewEvaluator(params, eval),
		encryptor: rlwe.NewEncryptor(params, sk), decryptor: rlwe.NewDecryptor(params, sk),
	}
	values := make([]float64, 1<<dim.Cols)
	for j := range values {
		values[j] = input[j%width]
	}
	pt := ckks.NewPlaintext(params, params.MaxLevel())
	pt.LogDimensions = dim
	checkSignedCKKSError(t, e.enc.Encode(values, pt))
	raw, err := e.encryptor.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	before, err := raw.MarshalBinary()
	checkSignedCKKSError(t, err)

	clearNormalize := func(n storiesPrefixNorm, x []float64) (coord float64, out []float64) {
		sum := 0.0
		for _, v := range x {
			sum += v * v
		}
		energy := sum/float64(width) + storiesPrefixRMSEpsilon
		if energy < n.Lower || energy > n.Upper {
			t.Fatalf("focused RMS fixture leaves its energy range at %.8g", energy)
		}
		coord = (2*energy - n.Upper - n.Lower) / (n.Upper - n.Lower)
		multiplier := real(storiesChebyshev(n.Chebyshev, complex(coord, 0)))
		out = make([]float64, width)
		for j, v := range x {
			out[j] = multiplier * v
		}
		return
	}
	coord1, norm1 := clearNormalize(norms[0], input)
	residual := storiesMatVec(matrix, norm1)
	for j := range residual {
		residual[j] += input[j]
	}
	coord2, norm2 := clearNormalize(norms[1], residual)
	stages := []struct {
		name  string
		want  []float64
		level int
	}{
		{"attention_energy_coordinate", []float64{coord1}, 18}, {"attention_normalized", norm1, 13},
		{"attention_residual", residual, 12}, {"ffn_energy_coordinate", []float64{coord2}, 11},
		{"ffn_normalized", norm2, 6},
	}
	const gate = 5e-4
	for _, arm := range []struct {
		name string
		plan *storiesFirstLayerPrefix
	}{
		{"stock", p},
		{"balanced", newStoriesFirstLayerPrefixWithScaleFactor(t, params, dim, matrix, norms, 64)},
	} {
		t.Run(arm.name, func(t *testing.T) {
			observed := 0
			stageErrors := make([]float64, len(stages))
			gotNorm, gotResidual := arm.plan.evaluate(t, e, raw, func(stage string, ct *rlwe.Ciphertext) {
				if observed >= len(stages) || stage != stages[observed].name || ct.Level() != stages[observed].level {
					t.Fatalf("unexpected first-layer stage %s at level %d", stage, ct.Level())
				}
				want := stages[observed].want
				for j, z := range inheritedDecode(t, e, ct, true) {
					diff := cmplx.Abs(z - complex(want[j%len(want)], 0))
					if !storiesFinite(diff) {
						t.Fatalf("first-layer %s slot %d nonfinite error", stage, j)
					}
					stageErrors[observed] = max(stageErrors[observed], diff)
				}
				t.Logf("%s max absolute error %.8g", stage, stageErrors[observed])
				observed++
			})
			if observed != len(stages) || gotNorm.Level() != 6 || gotResidual.Level() != 12 || !gotNorm.Scale.Equal(params.DefaultScale()) {
				t.Fatal("first-layer prefix missed its handoff")
			}
			factor := arm.plan.normalizationScaleFactor
			if stageErrors[0] > gate {
				t.Fatal("first-layer predecessor energy coordinate exceeds its gate")
			}
			if factor != 1 {
				for j, err := range stageErrors {
					if err > gate {
						t.Fatalf("balanced %s exceeds the CKKS gate: %.8g", stages[j].name, err)
					}
				}
				for j, z := range inheritedDecode(t, e, gotNorm, true) {
					diff := cmplx.Abs(z/complex(float64(factor), 0) - complex(norm2[j%width], 0))
					if !storiesFinite(diff) || diff > gate {
						t.Fatalf("balanced handoff missed its declared gain at slot %d: %.8g", j, diff)
					}
				}
			}
			after, err := raw.MarshalBinary()
			checkSignedCKKSError(t, err)
			if !bytes.Equal(before, after) {
				t.Fatal("encrypted first-layer prefix mutated the raw ciphertext")
			}
		})
	}
}
