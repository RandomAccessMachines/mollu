//go:build darwin || linux

package quantized

import (
	"math"
	"math/bits"
	"math/cmplx"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type singleQueryLayout struct {
	name              string
	coefficient       bool
	compact           bool
	foldBeforeRescale bool
}

var singleQueryLayouts = []singleQueryLayout{
	{name: "diagonal"},
	{name: "repeated_slots"},
	{name: "coefficient_trace", coefficient: true},
	{name: "compact_slots", compact: true},
	{name: "compact_coefficients", coefficient: true, compact: true},
}

type singleQueryPlan struct {
	layout   singleQueryLayout
	shared   *storiesFFNPlan
	terms    int
	orbit    int
	released ring.Dimensions
	operands []*rlwe.Plaintext
	down     []lintrans.LinearTransformation
}

func singleQueryColumn(f *storiesFFNFixture, hidden, feature, operand int, compact bool) complex128 {
	if hidden >= len(f.W1) {
		return 0
	}
	lo := complex(f.W1[hidden][feature]/f.GateScale, f.ComplexStep*f.W3[hidden][feature])
	if !compact {
		return lo
	}
	upper := feature + len(f.W2)/2
	hi := complex(f.W1[hidden][upper]/f.GateScale, f.ComplexStep*f.W3[hidden][upper])
	if operand == 0 {
		return (lo - 1i*hi) / 2
	}
	return cmplx.Conj((lo + 1i*hi) / 2)
}

func (p *singleQueryPlan) makeOperand(t *testing.T, f *storiesFFNFixture, start, operand int) *rlwe.Plaintext {
	t.Helper()
	params := p.shared.params
	top := params.MaxLevel()
	pt := ckks.NewPlaintext(params, top)
	pt.Scale = rlwe.NewScale(params.Q()[top])
	if !p.layout.coefficient {
		words := make([]complex128, params.MaxSlots())
		for i := 0; i < p.terms; i++ {
			for j := 0; j < p.orbit; j++ {
				words[i*p.orbit+j] = singleQueryColumn(f, start+j, i, operand, p.layout.compact)
			}
		}
		checkSignedCKKSError(t, ckks.NewEncoder(params).Encode(words, pt))
		return pt
	}

	// Each column is embedded at the public, smaller degree. Only its
	// plaintext coefficients are used. All ciphertexts keep the full ring.
	sub, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: bits.TrailingZeros(uint(2 * p.orbit)), Q: params.Q(), P: params.P(),
		LogDefaultScale: params.LogDefaultScale(), RingType: ring.Standard,
	})
	checkSignedCKKSError(t, err)
	enc := ckks.NewEncoder(sub)
	subRing := sub.RingQ().AtLevel(top)
	col := ckks.NewPlaintext(sub, top)
	col.Scale = pt.Scale
	words := make([]complex128, p.orbit)
	for i := 0; i < p.terms; i++ {
		for j := range words {
			words[j] = singleQueryColumn(f, start+j, i, operand, p.layout.compact) / complex(float64(p.terms), 0)
		}
		checkSignedCKKSError(t, enc.Encode(words, col))
		subRing.INTT(col.Value, col.Value)
		for limb, q := range params.Q() {
			for power, word := range col.Value.Coeffs[limb] {
				index := power*p.terms - i
				if index < 0 {
					index += params.N()
					if word != 0 {
						word = q - word
					}
				}
				pt.Value.Coeffs[limb][index] = word
			}
		}
	}
	params.RingQ().AtLevel(top).NTT(pt.Value, pt.Value)
	pt.IsBatched = false
	return pt
}

func newSingleQueryPlan(t *testing.T, f *storiesFFNFixture, params ckks.Parameters, layout singleQueryLayout) *singleQueryPlan {
	t.Helper()
	start := time.Now()
	full := newStoriesShape(t, f, 1, params)
	p := &singleQueryPlan{layout: layout, released: full.dim}
	if layout.name == "diagonal" {
		p.shared = newStoriesFFNPlan(t, f, params, 1, storiesStepRealBlockedEight, true)
		delete(p.shared.keyLevels, 1)
		return p
	}
	p.terms = len(f.W2)
	if layout.compact {
		p.terms /= 2
	}
	p.orbit = params.MaxSlots() / p.terms
	model := len(f.W2)
	if p.orbit < model || p.orbit%model != 0 || model != len(f.W1[0]) ||
		layout.compact && p.orbit < len(f.W1) {
		t.Fatal("single-query folded layout cannot supply its projected capacity")
	}
	s := storiesShape{model: model, batch: 1, slots: p.orbit,
		dim: ring.Dimensions{Cols: bits.TrailingZeros(uint(p.orbit))}}
	c := storiesBlockedEightPower(t, f.Chebyshev)
	p.shared = &storiesFFNPlan{arm: storiesStepRealBlockedEight, step: true, params: params,
		shape: s, hLevel: 1, gatedLevel: 1, keyLevels: map[uint64]int{},
		blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	foldLevel := params.MaxLevel() - 1
	if layout.foldBeforeRescale {
		foldLevel++
	}
	for shift := p.orbit; shift < params.MaxSlots(); shift *= 2 {
		p.shared.requireKey(params.GaloisElementForRotation(shift), foldLevel)
	}
	p.shared.requireKey(params.GaloisElementForComplexConjugation(), 1)
	if layout.compact {
		p.shared.requireKey(params.GaloisElementForComplexConjugation(), foldLevel)
	}
	for shift := model; shift < p.orbit; shift *= 2 {
		p.shared.collapse = append(p.shared.collapse, shift)
		p.shared.requireKey(params.GaloisElementForRotation(shift), 0)
	}
	gatedScale := storiesBlockedEightGeometry(params, params.MaxLevel()-1, params.DefaultScale(), p.shared.blockedEight)
	downScale := params.DefaultScale().Mul(rlwe.NewScale(params.Q()[1])).Div(gatedScale)
	enc := ckks.NewEncoder(params)
	for begin := 0; begin < len(f.W1); begin += p.orbit {
		folded := storiesFFNFixture{W2: make([][]float64, model)}
		for j, weights := range f.W2 {
			folded.W2[j] = weights[begin:min(begin+p.orbit, len(weights))]
		}
		p.down = append(p.down, p.shared.prepare(t, enc, s.down(&folded, 1), 1, downScale))
		p.operands = append(p.operands, p.makeOperand(t, f, begin, 0))
		if layout.compact {
			p.operands = append(p.operands, p.makeOperand(t, f, begin, 1))
		}
	}
	delete(p.shared.keyLevels, 1)
	p.shared.preparedCoeffBytes += uint64(len(p.operands)*params.N()*params.QCount()) * 8
	p.shared.preparationNS = time.Since(start).Nanoseconds()
	return p
}

func (p *singleQueryPlan) input(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture, row int) *rlwe.Plaintext {
	t.Helper()
	if p.layout.name == "diagonal" {
		return e.input(t, f, []int{row})
	}
	params := p.shared.params
	pt := ckks.NewPlaintext(params, params.MaxLevel())
	x := f.Inputs[row]
	if p.layout.coefficient {
		pt.IsBatched = false
		if p.layout.compact {
			sparse := make([]float64, params.N()/2+p.terms)
			copy(sparse[:p.terms], x[:p.terms])
			copy(sparse[params.N()/2:], x[p.terms:])
			x = sparse
		}
		checkSignedCKKSError(t, e.enc.Encode(x, pt))
		return pt
	}
	slots := make([]complex128, params.MaxSlots())
	for i := 0; i < p.terms; i++ {
		u := complex(x[i], 0)
		if p.layout.compact {
			u += complex(0, x[i+p.terms])
		}
		for j := 0; j < p.orbit; j++ {
			slots[p.orbit*i+j] = u
		}
	}
	checkSignedCKKSError(t, e.enc.Encode(slots, pt))
	return pt
}

func (p *singleQueryPlan) project(t *testing.T, e *storiesFFNEvaluator, ct *rlwe.Ciphertext) []*rlwe.Ciphertext {
	t.Helper()
	if p.layout.name == "diagonal" {
		z, _ := e.project(t, ct)
		return []*rlwe.Ciphertext{z}
	}
	result := make([]*rlwe.Ciphertext, len(p.operands))
	for i, weight := range p.operands {
		product, err := e.eval.MulNew(ct, weight)
		checkSignedCKKSError(t, err)
		if !p.layout.foldBeforeRescale {
			checkSignedCKKSError(t, e.eval.Rescale(product, product))
		}
		result[i] = product
	}
	tmp := ckks.NewCiphertext(p.shared.params, 1, result[0].Level())
	if p.layout.compact {
		// The negative operand is preconjugated in its column slots.
		// The two products share a level and scale when they are added.
		checkSignedCKKSError(t, e.eval.Conjugate(result[1], tmp))
		checkSignedCKKSError(t, e.eval.Add(result[0], tmp, result[0]))
		result = result[:1]
	}
	for _, z := range result {
		for shift := p.orbit; shift < p.shared.params.MaxSlots(); shift *= 2 {
			gal := p.shared.params.GaloisElementForRotation(shift)
			checkSignedCKKSError(t, e.eval.Automorphism(z, gal, tmp))
			checkSignedCKKSError(t, e.eval.Add(z, tmp, z))
		}
		if p.layout.foldBeforeRescale {
			checkSignedCKKSError(t, e.eval.Rescale(z, z))
		}
		z.IsBatched = true
		z.LogDimensions = p.shared.shape.dim
	}
	return result
}

func (p *singleQueryPlan) finish(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture, h []*rlwe.Ciphertext) (*rlwe.Ciphertext, time.Duration) {
	t.Helper()
	if p.layout.name == "diagonal" {
		return e.finish(t, h[0], f.ComplexStep)
	}
	var out *rlwe.Ciphertext
	for i, shard := range h {
		contribution, err := e.linear.EvaluateNew(shard, p.down[i])
		checkSignedCKKSError(t, err)
		if i == 0 {
			out = contribution
		} else {
			checkSignedCKKSError(t, e.eval.Add(out, contribution, out))
		}
	}
	start := time.Now()
	e.realOutput(t, out, f.ComplexStep)
	realSpan := time.Since(start)
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	for _, shift := range p.shared.collapse {
		c, err := e.eval.RotateNew(out, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, e.eval.Add(out, c, out))
	}
	// Each completed orbit now has period equal to the 64 released
	// coordinates. The wider logical tag exposes identical repetitions.
	out.LogDimensions = p.released
	return out, realSpan
}

func (p *singleQueryPlan) checkProjection(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture, row int, ct []*rlwe.Ciphertext) float64 {
	t.Helper()
	g, u := storiesMatVec(f.W1, f.Inputs[row]), storiesMatVec(f.W3, f.Inputs[row])
	residual := 0.0
	period := p.shared.shape.slots
	for shard, z := range ct {
		if z.LogDimensions != p.shared.shape.dim || z.Level() != p.shared.params.MaxLevel()-1 ||
			!z.IsNTT || z.IsMontgomery || !z.IsBatched || z.Degree() != 1 ||
			!z.Scale.Equal(p.shared.params.DefaultScale()) {
			t.Fatalf("%s gate metadata for row %d: %v", p.layout.name, row, z.MetaData)
		}
		plain := e.decryptor.DecryptNew(z)
		plain.LogDimensions = p.shared.params.LogMaxDimensions()
		slots := make([]complex128, p.shared.params.MaxSlots())
		checkSignedCKKSError(t, e.enc.Decode(plain, slots))
		for i, got := range slots {
			j := shard*period + i%period
			var want complex128
			if j < len(g) {
				want = complex(g[j]/f.GateScale, f.ComplexStep*u[j])
			}
			error := cmplx.Abs(got - want)
			if !storiesFinite(error) || error > 5e-4 {
				t.Fatalf("%s row %d projected slot %d shard %d: got %v want %v abs %.7g", p.layout.name, row, i, shard, got, want, error)
			}
			residual = max(residual, error)
		}
	}
	return residual
}

func (p *singleQueryPlan) run(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture, row int, inspect bool) (storiesFFNMeasurement, float64) {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuBefore := signedCKKSProcessUsage(t)
	start := time.Now()
	input := p.input(t, e, f, row)
	encoded := time.Now()
	ct, err := e.encryptor.EncryptNew(input)
	checkSignedCKKSError(t, err)
	encrypted := time.Now()
	ct, inputBytes := storiesRoundTrip(t, ct)
	request := time.Now()
	z := p.project(t, e, ct)
	projected := time.Now()
	var gateResidual float64
	if inspect {
		gateResidual = p.checkProjection(t, e, f, row, z)
	}
	h := make([]*rlwe.Ciphertext, len(z))
	for i, shard := range z {
		h[i] = e.activate(t, shard, nil)
	}
	activated := time.Now()
	result, realSpan := p.finish(t, e, f, h)
	finished := time.Now()
	result, outputBytes := storiesRoundTrip(t, result)
	response := time.Now()
	plain := e.decryptor.DecryptNew(result)
	decrypted := time.Now()
	words := make([]complex128, 1<<p.released.Cols)
	checkSignedCKKSError(t, e.enc.Decode(plain, words))
	released := make([]float64, len(f.W2))
	for j := range released {
		released[j] = real(words[j])
	}
	decoded := time.Now()
	cpuAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)
	m := storiesFFNMeasurement{
		Rows: []int{row}, EncodeNS: encoded.Sub(start).Nanoseconds(),
		EncryptNS: encrypted.Sub(encoded).Nanoseconds(), RequestCodecNS: request.Sub(encrypted).Nanoseconds(),
		ProjectionsNS: projected.Sub(request).Nanoseconds(), ActivationNS: activated.Sub(projected).Nanoseconds(),
		DownNS: finished.Sub(activated).Nanoseconds() - realSpan.Nanoseconds(), RealOutputNS: realSpan.Nanoseconds(),
		ResponseCodecNS: response.Sub(finished).Nanoseconds(), DecryptNS: decrypted.Sub(response).Nanoseconds(),
		DecodeNS: decoded.Sub(decrypted).Nanoseconds(), OnlineNS: finished.Sub(request).Nanoseconds(),
		CompleteNS: decoded.Sub(start).Nanoseconds(), InputBytes: inputBytes, OutputBytes: outputBytes,
		AllocatedBytes: after.TotalAlloc - before.TotalAlloc, Allocations: after.Mallocs - before.Mallocs,
		GCCycles: after.NumGC - before.NumGC, UserCPUNS: cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano(),
		SystemCPUNS:  cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano(),
		OutputDegree: result.Degree(), OutputLevel: result.Level(), OutputSlots: len(words),
		OutputLog2Scale: math.Log2(result.Scale.Float64()),
	}
	if !result.IsNTT || result.IsMontgomery || !result.IsBatched || result.Degree() != 1 ||
		result.Level() != 0 || result.LogDimensions != p.released || !storiesFinite(m.OutputLog2Scale) ||
		math.Abs(m.OutputLog2Scale-float64(p.shared.params.LogDefaultScale())) > 1e-6 {
		t.Fatalf("%s violates the output contract: %v", p.layout.name, result.MetaData)
	}
	wanted := f.plain(row, true)
	for j, got := range words {
		k := j % len(wanted)
		error := cmplx.Abs(got - complex(imag(wanted[k])/f.ComplexStep, 0))
		if !storiesFinite(error) || error > 5e-4 {
			t.Fatalf("%s row %d output slot %d correspondence %.8g", p.layout.name, row, j, error)
		}
		m.MaxBackendError = max(m.MaxBackendError, error)
		if j < len(released) {
			d := cmplx.Abs(complex(released[j]-f.Expected[row][j], imag(got)))
			m.SquaredResidual += d * d
			m.ExpectedEnergy += f.Expected[row][j] * f.Expected[row][j]
		}
	}
	m.AggregateError = math.Sqrt(m.SquaredResidual / m.ExpectedEnergy)
	m.WorstRowError = math.Sqrt(m.SquaredResidual) / max(math.Sqrt(m.ExpectedEnergy), math.Ldexp(1, -20))
	if !storiesFinite(m.AggregateError) || !storiesFinite(m.WorstRowError) {
		t.Fatalf("%s row %d nonfinite model error", p.layout.name, row)
	}
	return m, gateResidual
}

func TestBatch067SingleQueryToy(t *testing.T) {
	f := storiesCISmallFixture(t)
	makeRows := func(height, width, seed int) [][]float64 {
		weights := make([][]float64, height)
		for j := range weights {
			weights[j] = make([]float64, width)
			for i := range weights[j] {
				weights[j][i] = float64(((j+seed)*(i+seed+1))%13-6) / 32
			}
		}
		return weights
	}
	f.W1, f.W3, f.W2 = makeRows(19, 8, 1), makeRows(19, 8, 2), makeRows(8, 19, 3)
	f.Inputs = makeRows(3, 8, 4)
	for i, x := range f.Inputs {
		g, u := storiesMatVec(f.W1, x), storiesMatVec(f.W3, x)
		for j := range g {
			g[j] *= u[j] / (1 + math.Exp(-g[j]))
		}
		f.Expected[i] = storiesMatVec(f.W2, g)
	}
	f.validate(t)
	params := storiesCIParameters(t, 8, ring.Standard)
	sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
	for _, late := range []bool{false, true} {
		for _, layout := range singleQueryLayouts {
			if late && layout.name == "diagonal" {
				continue
			}
			layout.foldBeforeRescale = late
			p := newSingleQueryPlan(t, &f, params, layout)
			e := newStoriesFFNEvaluator(t, p.shared, sk)
			for row := range f.Inputs {
				p.run(t, e, &f, row, true)
			}
		}
	}
}
