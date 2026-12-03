//go:build darwin || linux

package quantized

import (
	"bytes"
	"math"
	"math/big"
	"math/cmplx"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const storiesRestoredCommutedGateBoost = 4

var storiesRestoredCommutedModuli = [...]uint64{
	140737488486401, 68718428161, 68720459777, 68720066561,
	68722032641, 68725309441, 274927845377, 17176854529,
	17183408129, 17183932417, 17175674881, 87961108481,
	1099876728833, 17173774337, 17186357249, 17186947073,
	17172791297, 71468187649,
}

type storiesRestoredCommutedRMS struct {
	params             ckks.Parameters
	dim                ring.Dimensions
	width              int
	keyLevels          map[uint64]int
	relinLevel         int
	preparedCoeffBytes uint64
	preparationNS      int64
	gateLevel          int
	residualLevel      int
	gateScale          rlwe.Scale
	rms                [2]storiesPrefixRMS
	attention, gate    lintrans.LinearTransformation
}

func newStoriesRestoredCommutedRMS(t *testing.T, params ckks.Parameters, f *storiesLayerFixture) *storiesRestoredCommutedRMS {
	t.Helper()
	start := time.Now()
	q := params.Q()
	if !slices.Equal(q, storiesRestoredCommutedModuli[:]) || !slices.Equal(params.P(), storiesCIP) ||
		params.RingType() != ring.Standard || params.LogN() > 15 || !params.NTTFlag() ||
		!params.DefaultScale().Equal(rlwe.NewScale(1<<34)) || params.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("restored commuted RMS requires the frozen 18-Q chain and one special prime")
	}
	const width = 64
	if f == nil || len(f.Attention) != width || len(f.FFN.W2) != width || len(f.FFN.W1) != 172 ||
		len(f.FFN.W3) != len(f.FFN.W1) || !storiesFinite(f.FFN.GateScale) || f.FFN.GateScale <= 0 ||
		!storiesFinite(f.FFN.ComplexStep) || f.FFN.ComplexStep <= 0 {
		t.Fatal("invalid restored commuted RMS feature shape or paired gate factors")
	}
	shape := newStoriesShape(t, &f.FFN, 1, params)
	p := &storiesRestoredCommutedRMS{params: params, dim: shape.dim, width: width, keyLevels: map[uint64]int{},
		relinLevel: 17, gateLevel: 5, residualLevel: 11,
		gateScale: params.DefaultScale().Mul(rlwe.NewScale(storiesRestoredCommutedGateBoost))}
	for i, n := range f.Norms {
		if !storiesFinite(n.Lower) || !storiesFinite(n.Upper) || n.Lower <= 0 || n.Upper <= n.Lower ||
			len(n.Chebyshev) != storiesPrefixPolyDegree+1 || n.Chebyshev[storiesPrefixPolyDegree] == 0 {
			t.Fatal("invalid restored commuted inverse RMS domain or degree")
		}
		for _, coefficient := range n.Chebyshev {
			if !storiesFinite(coefficient) {
				t.Fatal("nonfinite restored commuted inverse RMS coefficient")
			}
		}
		radius := (n.Upper - n.Lower) / 2
		adjustment := float64(width) * radius
		shift := (storiesPrefixRMSEpsilon - (n.Lower + radius)) / radius
		if adjustment <= 0 || !storiesFinite(adjustment) || !storiesFinite(shift) {
			t.Fatal("nonfinite restored commuted energy coordinate")
		}
		p.rms[i] = storiesPrefixRMS{scaleAdjustment: rlwe.NewScale(adjustment), shift: shift,
			polynomial: bignum.NewPolynomial(bignum.Chebyshev, n.Chebyshev, [2]float64{-1, 1})}
	}

	attention := lintrans.Diagonals[complex128]{}
	for j, row := range f.Attention {
		if len(row) != width {
			t.Fatal("restored commuted attention map must be square")
		}
		for i, weight := range row {
			if !storiesFinite(weight) {
				t.Fatal("nonfinite restored commuted attention weight")
			}
			for slot := j; slot < shape.slots; slot += width {
				shape.set(attention, (i-j)&(width-1), slot, complex(weight, 0))
			}
		}
	}
	for j, row := range f.FFN.W1 {
		if len(row) != width || len(f.FFN.W3[j]) != width {
			t.Fatal("invalid restored commuted W1/W3 dimensions")
		}
		for i, weight := range row {
			if !storiesFinite(weight/f.FFN.GateScale) || !storiesFinite(f.FFN.W3[j][i]*f.FFN.ComplexStep) {
				t.Fatal("nonfinite restored commuted W1/W3 weight")
			}
		}
	}
	gate := shape.project(&f.FFN, storiesStepRealBlockedEight)[0]
	if len(attention) == 0 || len(gate) == 0 {
		t.Fatal("restored commuted affine plans require nonzero diagonals")
	}
	prepare := &storiesFFNPlan{params: params, shape: shape, keyLevels: p.keyLevels}
	for shift := 1; shift < width; shift *= 2 {
		// The first energy sum has the higher cap for both uses.
		prepare.requireKey(params.GaloisElementForRotation(shift), p.relinLevel-1)
	}
	enc := ckks.NewEncoder(params)
	p.attention = prepare.prepare(t, enc, attention, 13, rlwe.NewScale(q[13]))
	p.gate = prepare.prepare(t, enc, gate, 7, rlwe.NewScale(q[7]))
	delete(p.keyLevels, 1)
	p.preparedCoeffBytes = prepare.preparedCoeffBytes
	p.preparationNS = time.Since(start).Nanoseconds()
	return p
}

func (p *storiesRestoredCommutedRMS) check(t *testing.T, name string, ct *rlwe.Ciphertext, level int, scale rlwe.Scale) {
	t.Helper()
	if ct == nil || ct.MetaData == nil || ct.Degree() != 1 || ct.Level() != level || ct.N() != p.params.N() ||
		ct.Value[1].Level() != level || ct.Value[1].N() != p.params.N() || !ct.IsBatched || !ct.IsNTT || ct.IsMontgomery ||
		ct.LogDimensions != p.dim || ct.Scale.Mod != nil || !ct.Scale.Equal(scale) {
		t.Fatalf("invalid restored commuted ciphertext at %s", name)
	}
}

func (p *storiesRestoredCommutedRMS) inverseRoot(t *testing.T, e *storiesFFNEvaluator, in *rlwe.Ciphertext,
	norm storiesPrefixRMS, level int, target rlwe.Scale, stage string, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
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
	energyName := stage + "_energy_coordinate"
	energyScale := in.Scale.Mul(in.Scale).Div(rlwe.NewScale(storiesRestoredCommutedModuli[in.Level()])).Mul(norm.scaleAdjustment)
	p.check(t, energyName, energy, in.Level()-1, energyScale)
	if inspect != nil {
		inspect(energyName, energy)
	}

	inverse, err := e.poly.Evaluate(energy, norm.polynomial, target)
	checkSignedCKKSError(t, err)
	if !inverse.Scale.Equal(target) {
		// Retag only the native polynomial evaluator's bounded metadata error.
		delta := new(big.Float).Sub(&inverse.Scale.Value, &target.Value)
		if delta.Abs(delta).Cmp(new(big.Float).SetMantExp(&target.Value, -100)) > 0 {
			t.Fatalf("restored commuted %s inverse root misses its join scale", stage)
		}
		inverse.Scale = target
	}
	inverseName := stage + "_inverse_root"
	p.check(t, inverseName, inverse, level, target)
	if inspect != nil {
		inspect(inverseName, inverse)
	}
	return inverse
}

func (p *storiesRestoredCommutedRMS) join(t *testing.T, e *storiesFFNEvaluator, in *rlwe.Ciphertext,
	norm storiesPrefixRMS, transform lintrans.LinearTransformation, inverseScale rlwe.Scale, stage string,
	inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	level := transform.LevelQ - 1
	inverse := p.inverseRoot(t, e, in, norm, level, inverseScale, stage, inspect)
	// The view borrows input coefficients for the out-of-place public map.
	view, err := rlwe.NewCiphertextAtLevelFromPoly(transform.LevelQ, in.Value)
	checkSignedCKKSError(t, err)
	*view.MetaData = *in.MetaData
	affine, err := e.linear.EvaluateNew(view, transform)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(affine, affine))
	affineName := stage + "_affine"
	p.check(t, affineName, affine, level, p.params.DefaultScale())
	if inspect != nil {
		inspect(affineName, affine)
	}
	product, err := e.eval.MulRelinNew(affine, inverse)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(product, product))
	return product
}

// evaluate borrows raw without mutation. The synchronous inspector may read
// each checkpoint until it returns. The attention product becomes the residual
// in place once that product has been inspected.
func (p *storiesRestoredCommutedRMS) evaluate(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
	inspect func(string, *rlwe.Ciphertext)) (gate, residual *rlwe.Ciphertext) {
	t.Helper()
	if e == nil || e.eval == nil || !e.eval.GetRLWEParameters().Equal(p.params.GetRLWEParameters()) {
		t.Fatal("restored commuted RMS evaluator uses a different parameter basis")
	}
	scale := p.params.DefaultScale()
	p.check(t, "input", raw, p.relinLevel, scale)
	residual = p.join(t, e, raw, p.rms[0], p.attention, rlwe.NewScale(storiesRestoredCommutedModuli[12]), "attention", inspect)
	p.check(t, "attention_product", residual, p.residualLevel, scale)
	if inspect != nil {
		inspect("attention_product", residual)
	}
	checkSignedCKKSError(t, e.eval.Add(residual, raw, residual))
	p.check(t, "attention_residual", residual, p.residualLevel, scale)
	if inspect != nil {
		inspect("attention_residual", residual)
	}
	gate = p.join(t, e, residual, p.rms[1], p.gate,
		rlwe.NewScale(storiesRestoredCommutedGateBoost*storiesRestoredCommutedModuli[6]), "ffn", inspect)
	p.check(t, "gate", gate, p.gateLevel, p.gateScale)
	if inspect != nil {
		inspect("gate", gate)
	}
	return gate, residual
}

func TestBatch088RestoredCommutedRMS(t *testing.T) {
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 10, Q: storiesRestoredCommutedModuli[:],
		P: storiesCIP, LogDefaultScale: 34, RingType: ring.Standard})
	checkSignedCKKSError(t, err)
	const width, hidden = 64, 172
	f := &storiesLayerFixture{Attention: make([][]float64, width),
		Norms: [2]storiesPrefixNorm{{Lower: 0.03, Upper: 0.16}, {Lower: 0.06, Upper: 0.22}},
		FFN: storiesFFNFixture{W1: make([][]float64, hidden), W3: make([][]float64, hidden), W2: make([][]float64, width),
			GateScale: 5, ComplexStep: 1.0 / 64}}
	input := make([]float64, width)
	for j := range width {
		input[j] = 0.2*math.Sin(float64(j+1)*1.13) + 0.4*math.Cos(float64(j+2)*0.31)
		f.Attention[j] = make([]float64, width)
		for i := range width {
			f.Attention[j][i] = 0.0001 * math.Sin(float64((j+1)*(i+3)))
		}
		f.Attention[j][j] += 0.03
		f.Attention[j][(j+7)%width] -= 0.015
		f.Attention[j][(j+43)%width] += 0.008
	}
	for j := range hidden {
		f.FFN.W1[j], f.FFN.W3[j] = make([]float64, width), make([]float64, width)
		for i := range width {
			f.FFN.W1[j][i] = 0.04 * math.Sin(float64((j+1)*(i+3)))
			f.FFN.W3[j][i] = 0.03 * math.Cos(float64((j+4)*(i+1)))
		}
	}
	for i, norm := range f.Norms {
		interval := bignum.Interval{A: *big.NewFloat(norm.Lower), B: *big.NewFloat(norm.Upper), Nodes: storiesPrefixPolyDegree}
		fit := bignum.ChebyshevApproximation(func(x float64) float64 { return 1 / math.Sqrt(x) }, interval)
		for _, coefficient := range fit.Coeffs {
			f.Norms[i].Chebyshev = append(f.Norms[i].Chebyshev, real(coefficient.Complex128()))
		}
	}
	p := newStoriesRestoredCommutedRMS(t, params, f)
	provision := storiesWidePrefixPlan{prefix: &storiesFirstLayerPrefix{params: params, keyLevels: p.keyLevels}}
	e, keys, _ := provision.build(t, rlwe.NewKeyGenerator(params).GenSecretKeyNew())
	caps := map[int]int{}
	for _, key := range keys {
		if key.PLevel != 0 || key.Digits != key.QLevel+1 {
			t.Fatal("invalid restored commuted key basis or digit inventory")
		}
		caps[key.QLevel]++
	}
	if len(caps) != 3 || caps[17] != 1 || caps[16] != 6 || caps[13] != 8 ||
		p.preparedCoeffBytes != uint64(64*params.N()*((13+2)+(7+2))*8) {
		t.Fatal("unexpected restored commuted prefix key caps or prepared payload")
	}
	slots := 1 << p.dim.Cols
	words := make([]float64, slots)
	for j := range words {
		words[j] = input[j%width]
	}
	pt := ckks.NewPlaintext(params, params.MaxLevel())
	pt.LogDimensions = p.dim
	checkSignedCKKSError(t, e.enc.Encode(words, pt))
	raw, err := e.encryptor.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	before, err := raw.MarshalBinary()
	checkSignedCKKSError(t, err)

	// Normalize before the maps in the clear reference.
	normalized := func(x []float64, norm storiesPrefixNorm) ([]float64, complex128, complex128) {
		var squares float64
		for _, v := range x {
			squares += v * v
		}
		energy := squares/float64(len(x)) + storiesPrefixRMSEpsilon
		if energy < norm.Lower || energy > norm.Upper {
			t.Fatal("restored commuted small fixture left the fitted energy interval")
		}
		z := complex((2*energy-norm.Upper-norm.Lower)/(norm.Upper-norm.Lower), 0)
		root := storiesChebyshev(norm.Chebyshev, z)
		out := make([]float64, len(x))
		for j, v := range x {
			out[j] = real(root) * v
		}
		return out, z, root
	}
	complexify := func(row []float64) []complex128 {
		packed := make([]complex128, len(row))
		for j, value := range row {
			packed[j] = complex(value, 0)
		}
		return packed
	}
	packedGate := func(row []float64) []complex128 {
		g, u := storiesMatVec(f.FFN.W1, row), storiesMatVec(f.FFN.W3, row)
		packed := make([]complex128, slots)
		for j := range g {
			packed[j] = complex(g[j]/f.FFN.GateScale, f.FFN.ComplexStep*u[j])
		}
		return packed
	}
	attentionNorm, attentionZ, attentionRoot := normalized(input, f.Norms[0])
	product := storiesMatVec(f.Attention, attentionNorm)
	residual := make([]float64, width)
	for j := range residual {
		residual[j] = input[j] + product[j]
	}
	ffnNorm, ffnZ, ffnRoot := normalized(residual, f.Norms[1])
	stages := []struct {
		name  string
		want  []complex128
		level int
	}{
		{"attention_energy_coordinate", []complex128{attentionZ}, 16},
		{"attention_inverse_root", []complex128{attentionRoot}, 12},
		{"attention_affine", complexify(storiesMatVec(f.Attention, input)), 12},
		{"attention_product", complexify(product), 11},
		{"attention_residual", complexify(residual), 11},
		{"ffn_energy_coordinate", []complex128{ffnZ}, 10},
		{"ffn_inverse_root", []complex128{ffnRoot}, 6},
		{"ffn_affine", packedGate(residual), 6},
		{"gate", packedGate(ffnNorm), 5},
	}
	seen := 0
	gate, residualCT := p.evaluate(t, e, raw, func(stage string, ct *rlwe.Ciphertext) {
		if seen >= len(stages) || stage != stages[seen].name || ct.Level() != stages[seen].level {
			t.Fatalf("unexpected restored commuted stage %s at level %d", stage, ct.Level())
		}
		want := stages[seen].want
		for slot, value := range inheritedDecode(t, e, ct, true) {
			if diff := cmplx.Abs(value - want[slot%len(want)]); !storiesFinite(diff) || diff > storiesWidePrefixGate {
				t.Fatalf("restored commuted %s slot %d error %.9g", stage, slot, diff)
			}
		}
		seen++
	})
	if seen != len(stages) || !gate.Scale.Equal(rlwe.NewScale(1<<36)) || !residualCT.Scale.Equal(rlwe.NewScale(1<<34)) {
		t.Fatal("restored commuted small fixture missed a stage or output scale")
	}
	after, err := raw.MarshalBinary()
	checkSignedCKKSError(t, err)
	if !bytes.Equal(before, after) {
		t.Fatal("restored commuted RMS mutated its input")
	}
}
