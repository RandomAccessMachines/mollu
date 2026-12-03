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

const storiesCommutedScaleFactor = 64

type storiesCommutedRMS struct {
	params             ckks.Parameters
	dim                ring.Dimensions
	width              int
	keyLevels          map[uint64]int
	relinLevel         int
	preparedCoeffBytes uint64
	preparationNS      int64
	gateLevel          int
	residualLevel      int
	rms                [2]storiesPrefixRMS
	attention, gate    lintrans.LinearTransformation
}

func newStoriesCommutedRMS(t *testing.T, params ckks.Parameters, f *storiesLayerFixture) *storiesCommutedRMS {
	t.Helper()
	start := time.Now()
	wantQ := slices.Clone(storiesLayerModuli[:18])
	wantQ[17], wantQ[11] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	if !slices.Equal(params.Q(), wantQ) || params.RingType() != ring.Standard || params.LogDefaultScale() != 34 ||
		params.LevelsConsumedPerRescaling() != 1 || (params.PCount() != 1 && params.PCount() != 2) {
		t.Fatal("commuted RMS needs the frozen 18-Q chain and one or two special primes")
	}
	shape := newStoriesShape(t, &f.FFN, 1, params)
	width := shape.model
	if width != 64 || len(f.Attention) != width || len(f.FFN.W1) < width || len(f.FFN.W1) != len(f.FFN.W3) ||
		!storiesFinite(f.FFN.GateScale) || f.FFN.GateScale <= 0 || !storiesFinite(f.FFN.ComplexStep) || f.FFN.ComplexStep <= 0 {
		t.Fatal("wrong commuted RMS feature shape or paired gate factors")
	}
	p := &storiesCommutedRMS{params: params, dim: shape.dim, width: width,
		keyLevels: map[uint64]int{}, relinLevel: 17, gateLevel: 5, residualLevel: 11}
	for i, n := range f.Norms {
		if n.Lower <= 0 || n.Upper <= n.Lower || !storiesFinite(n.Lower) || !storiesFinite(n.Upper) ||
			len(n.Chebyshev) != storiesPrefixPolyDegree+1 || n.Chebyshev[storiesPrefixPolyDegree] == 0 {
			t.Fatal("invalid commuted inverse-RMS domain or degree")
		}
		for _, coefficient := range n.Chebyshev {
			if !storiesFinite(coefficient) {
				t.Fatal("nonfinite inverse-RMS coefficient")
			}
		}
		radius := (n.Upper - n.Lower) / 2
		p.rms[i] = storiesPrefixRMS{
			scaleAdjustment: rlwe.NewScale(float64(width) * radius),
			shift:           (storiesPrefixRMSEpsilon - (n.Lower + radius)) / radius,
			polynomial:      bignum.NewPolynomial(bignum.Chebyshev, n.Chebyshev, [2]float64{-1, 1}),
		}
	}
	attention := lintrans.Diagonals[complex128]{}
	for j, row := range f.Attention {
		if len(row) != width {
			t.Fatal("commuted attention map must be square")
		}
		for i, w := range row {
			if !storiesFinite(w) {
				t.Fatal("nonfinite attention weight")
			}
			for slot := j; slot < shape.slots; slot += width {
				shape.set(attention, (i-j)&(width-1), slot, complex(w, 0))
			}
		}
	}
	for j, row := range f.FFN.W1 {
		if len(row) != width || len(f.FFN.W3[j]) != width {
			t.Fatal("wrong paired W1/W3 dimensions")
		}
		for i, w := range row {
			if !storiesFinite(w) || !storiesFinite(f.FFN.W3[j][i]) {
				t.Fatal("nonfinite paired W1/W3 weight")
			}
		}
	}
	// The earlier sum already covers the second inverse root's rotations.
	for shift := 1; shift < width; shift *= 2 {
		p.keyLevels[params.GaloisElementForRotation(shift)] = 16
	}
	enc := ckks.NewEncoder(params)
	p.attention = p.prepare(t, enc, attention, 13)
	p.gate = p.prepare(t, enc, shape.project(&f.FFN, storiesStepRealBlockedEight)[0], 7)
	p.preparationNS = time.Since(start).Nanoseconds()
	return p
}

func (p *storiesCommutedRMS) prepare(t *testing.T, enc *ckks.Encoder,
	diagonals lintrans.Diagonals[complex128], level int) lintrans.LinearTransformation {
	t.Helper()
	if len(diagonals) == 0 {
		t.Fatal("commuted affine plan needs at least one nonzero diagonal")
	}
	levelP := p.params.MaxLevelP()
	weightScale := rlwe.NewScale(p.params.Q()[level]).Div(rlwe.NewScale(storiesCommutedScaleFactor))
	transform := lintrans.NewTransformation(p.params, lintrans.Parameters{
		DiagonalsIndexList: diagonals.DiagonalsIndexList(), LevelQ: level, LevelP: levelP,
		Scale: weightScale, LogDimensions: p.dim, LogBabyStepGiantStepRatio: 0,
	})
	checkSignedCKKSError(t, lintrans.Encode(enc, diagonals, transform))
	for _, element := range transform.GaloisElements(p.params) {
		if element != 1 {
			p.keyLevels[element] = max(p.keyLevels[element], level)
		}
	}
	p.preparedCoeffBytes += uint64(len(transform.Vec)*p.params.N()*(level+levelP+2)) * 8
	return transform
}

func (p *storiesCommutedRMS) inverseRoot(t *testing.T, e *storiesFFNEvaluator, in *rlwe.Ciphertext,
	norm storiesPrefixRMS, stage string, inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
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
	if inspect != nil {
		inspect(stage+"_energy_coordinate", energy)
	}
	level := in.Level() - storiesPrefixRMSDepth + 1
	target := rlwe.NewScale(p.params.Q()[level]).Mul(rlwe.NewScale(storiesCommutedScaleFactor))
	out, err := e.poly.Evaluate(energy, norm.polynomial, target)
	checkSignedCKKSError(t, err)
	if out.Level() != level {
		t.Fatalf("commuted inverse root at level %d, expected %d", out.Level(), level)
	}
	if !out.Scale.Equal(target) {
		delta := new(big.Float).Sub(&out.Scale.Value, &target.Value)
		if delta.Abs(delta).Cmp(new(big.Float).SetMantExp(&target.Value, -100)) > 0 {
			t.Fatal("commuted inverse root misses its product scale")
		}
		out.Scale = target
	}
	if inspect != nil {
		inspect(stage+"_inverse_root", out)
	}
	return out
}

func (p *storiesCommutedRMS) normalizedAffine(t *testing.T, e *storiesFFNEvaluator, in *rlwe.Ciphertext,
	norm storiesPrefixRMS, transform lintrans.LinearTransformation, stage string,
	inspect func(string, *rlwe.Ciphertext)) *rlwe.Ciphertext {
	t.Helper()
	inverse := p.inverseRoot(t, e, in, norm, stage, inspect)
	// This view owns its metadata and only lends the active coefficient limbs
	// to the out-of-place transform. Both branches read the original input.
	view, err := rlwe.NewCiphertextAtLevelFromPoly(transform.LevelQ, in.Value)
	checkSignedCKKSError(t, err)
	*view.MetaData = *in.MetaData
	affine, err := e.linear.EvaluateNew(view, transform)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(affine, affine))
	wantScale := p.params.DefaultScale().Div(rlwe.NewScale(storiesCommutedScaleFactor))
	if affine.Level() != inverse.Level() || !affine.Scale.Equal(wantScale) || affine.LogDimensions != p.dim {
		t.Fatal("commuted affine branch failed product scale or level alignment")
	}
	out, err := e.eval.MulRelinNew(affine, inverse)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	if out.Level() != inverse.Level()-1 || !out.Scale.Equal(p.params.DefaultScale()) || out.LogDimensions != p.dim {
		t.Fatal("commuted product failed nominal-scale output contract")
	}
	return out
}

// evaluate returns the complex gate in ordinary padded order at level five
// and the attention residual at level eleven. The synchronous callback borrows
// each live checkpoint for qualification.
func (p *storiesCommutedRMS) evaluate(t *testing.T, e *storiesFFNEvaluator, raw *rlwe.Ciphertext,
	inspect func(string, *rlwe.Ciphertext)) (gate, residual *rlwe.Ciphertext) {
	t.Helper()
	if raw.MetaData == nil || raw.N() != p.params.N() || raw.Degree() != 1 || raw.Level() != p.relinLevel ||
		!raw.IsBatched || !raw.IsNTT || raw.IsMontgomery || raw.LogDimensions != p.dim || !raw.Scale.Equal(p.params.DefaultScale()) {
		t.Fatal("invalid encrypted commuted-RMS input representation")
	}
	residual = p.normalizedAffine(t, e, raw, p.rms[0], p.attention, "attention", inspect)
	checkSignedCKKSError(t, e.eval.Add(residual, raw, residual))
	if inspect != nil {
		inspect("attention_residual", residual)
	}
	gate = p.normalizedAffine(t, e, residual, p.rms[1], p.gate, "ffn", inspect)
	if gate.Level() != p.gateLevel || residual.Level() != p.residualLevel {
		t.Fatal("unexpected commuted-RMS handoff levels")
	}
	if inspect != nil {
		inspect("gate", gate)
	}
	return gate, residual
}

func TestBatch083CommutedRMS(t *testing.T) {
	q := slices.Clone(storiesLayerModuli[:18])
	q[17], q[11] = storiesAttentionSquarePrime, storiesFFNSquarePrime
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 10, Q: q,
		P: []uint64{storiesCIP[0], storiesPrefixExtraP}, LogDefaultScale: 34, RingType: ring.Standard})
	checkSignedCKKSError(t, err)
	const width, hidden = 64, 172
	f := &storiesLayerFixture{
		Attention: make([][]float64, width),
		Norms:     [2]storiesPrefixNorm{{Lower: 0.03, Upper: 0.16}, {Lower: 0.06, Upper: 0.22}},
		FFN: storiesFFNFixture{W1: make([][]float64, hidden), W3: make([][]float64, hidden), W2: make([][]float64, width),
			GateScale: 5, ComplexStep: 1.0 / 64},
	}
	input := make([]float64, width)
	for j := range width {
		input[j] = 0.2*math.Sin(float64(j+1)*1.13) + 0.4*math.Cos(float64(j+2)*0.31)
		f.Attention[j] = make([]float64, width)
		f.Attention[j][j] = 0.03
		f.Attention[j][(j+7)%width] = -0.015
		f.Attention[j][(j+43)%width] = 0.008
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
	p := newStoriesCommutedRMS(t, params, f)
	base := storiesWidePrefixPlan{prefix: &storiesFirstLayerPrefix{params: params, keyLevels: p.keyLevels}}
	e, keys, _ := base.build(t, rlwe.NewKeyGenerator(params).GenSecretKeyNew())
	if len(keys) != len(p.keyLevels)+1 || keys[0].QLevel != p.relinLevel || keys[0].PLevel != 1 {
		t.Fatal("commuted toy key bank misses its exact cap inventory")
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

	// Clear reference normalizes before the maps in both stages.
	normalized := func(x []float64, norm storiesPrefixNorm) ([]float64, float64, float64) {
		squares := 0.0
		for _, v := range x {
			squares += v * v
		}
		energy := squares/float64(len(x)) + storiesPrefixRMSEpsilon
		if energy < norm.Lower || energy > norm.Upper {
			t.Fatal("commuted toy left its fitted energy interval")
		}
		z := (2*energy - norm.Upper - norm.Lower) / (norm.Upper - norm.Lower)
		root := real(storiesChebyshev(norm.Chebyshev, complex(z, 0)))
		out := make([]float64, len(x))
		for i, v := range x {
			out[i] = root * v
		}
		return out, z, root
	}
	attentionNorm, attentionZ, attentionRoot := normalized(input, f.Norms[0])
	residual := storiesMatVec(f.Attention, attentionNorm)
	residualReference := make([]complex128, width)
	for j := range residual {
		residual[j] += input[j]
		residualReference[j] = complex(residual[j], 0)
	}
	ffnNorm, ffnZ, ffnRoot := normalized(residual, f.Norms[1])
	g, u := storiesMatVec(f.FFN.W1, ffnNorm), storiesMatVec(f.FFN.W3, ffnNorm)
	gateReference := make([]complex128, slots)
	for j := range g {
		gateReference[j] = complex(g[j]/f.FFN.GateScale, f.FFN.ComplexStep*u[j])
	}
	stages := []struct {
		name  string
		want  []complex128
		level int
	}{
		{"attention_energy_coordinate", []complex128{complex(attentionZ, 0)}, 16},
		{"attention_inverse_root", []complex128{complex(attentionRoot, 0)}, 12},
		{"attention_residual", residualReference, 11},
		{"ffn_energy_coordinate", []complex128{complex(ffnZ, 0)}, 10},
		{"ffn_inverse_root", []complex128{complex(ffnRoot, 0)}, 6},
		{"gate", gateReference, 5},
	}
	seen := 0
	gate, residualCT := p.evaluate(t, e, raw, func(stage string, ct *rlwe.Ciphertext) {
		if seen >= len(stages) || stage != stages[seen].name || ct.Level() != stages[seen].level {
			t.Fatalf("unexpected commuted stage %s at level %d", stage, ct.Level())
		}
		want := stages[seen].want
		for slot, v := range inheritedDecode(t, e, ct, true) {
			if err := cmplx.Abs(v - want[slot%len(want)]); !storiesFinite(err) || err > 5e-4 {
				t.Fatalf("commuted %s slot %d error %.9g", stage, slot, err)
			}
		}
		seen++
	})
	if seen != len(stages) || !gate.Scale.Equal(params.DefaultScale()) || !residualCT.Scale.Equal(params.DefaultScale()) {
		t.Fatal("commuted toy missed its nominal-scale gate and residual")
	}
	after, err := raw.MarshalBinary()
	checkSignedCKKSError(t, err)
	if !bytes.Equal(before, after) {
		t.Fatal("commuted native prefix mutated its raw input")
	}
}
