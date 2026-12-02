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

type inheritedFFNPlan struct {
	name    string
	core    *storiesFFNPlan
	stride  int
	weights [2]*rlwe.Plaintext
}

func newInheritedDiagonal(t *testing.T, f *storiesFFNFixture, params ckks.Parameters) *inheritedFFNPlan {
	t.Helper()
	p := newSingleQueryPlan(t, f, params, singleQueryLayouts[0])
	return &inheritedFFNPlan{name: "diagonal", core: p.shared, stride: 1}
}

func inheritedStripedDown(f *storiesFFNFixture, stride, slots int) lintrans.Diagonals[complex128] {
	model := len(f.W2)
	out := lintrans.Diagonals[complex128]{}
	for k, row := range f.W2 {
		for j, w := range row {
			if w == 0 {
				continue
			}
			dest := (j/model*model + k) * stride
			offset := (j*stride - dest) & (slots - 1)
			if out[offset] == nil {
				out[offset] = make([]complex128, slots)
			}
			out[offset][dest] = complex(w, 0)
		}
	}
	return out
}

func inheritedDownScale(p *storiesFFNPlan) rlwe.Scale {
	scale := storiesBlockedEightGeometry(p.params, p.params.MaxLevel()-1,
		p.params.DefaultScale(), p.blockedEight)
	return p.params.DefaultScale().Mul(rlwe.NewScale(p.params.Q()[1])).Div(scale)
}

func newInheritedStriped(t *testing.T, f *storiesFFNFixture, params ckks.Parameters) *inheritedFFNPlan {
	t.Helper()
	start := time.Now()
	model, slots := len(f.W2), params.MaxSlots()
	stride := model / 2
	if model < 4 || bits.OnesCount(uint(model)) != 1 || len(f.W1[0]) != model ||
		len(f.W1)*stride > slots || slots%(model*stride) != 0 {
		t.Fatal("unsupported inherited periodic input and hidden shape")
	}
	s := storiesShape{model: model, slots: slots, batch: 1, dim: params.LogMaxDimensions()}
	c := storiesBlockedEightPower(t, f.Chebyshev)
	p := &storiesFFNPlan{params: params, shape: s, arm: storiesStepRealBlockedEight,
		step: true, hLevel: 1, gatedLevel: 1, keyLevels: map[uint64]int{},
		blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	plan := &inheritedFFNPlan{name: "striped", core: p, stride: stride}
	enc := ckks.NewEncoder(params)
	q := params.Q()
	top := params.MaxLevel()
	var weights [2][]complex128
	for i := range weights {
		weights[i] = make([]complex128, slots)
		plan.weights[i] = ckks.NewPlaintext(params, top)
		plan.weights[i].Scale = rlwe.NewScale(q[top])
	}
	for j := range f.W1 {
		for i := 0; i < stride; i++ {
			lo := singleQueryColumn(f, j, i, 0, false)
			hi := singleQueryColumn(f, j, i+stride, 0, false)
			if j%2 == 1 {
				lo, hi = hi, lo
			}
			weights[0][j*stride+i] = lo
			weights[1][j*stride+i] = hi
		}
	}
	for i := range weights {
		checkSignedCKKSError(t, enc.Encode(weights[i], plan.weights[i]))
	}
	p.preparedCoeffBytes += uint64(2*params.N()*params.QCount()) * 8
	for shift := 1; shift <= stride; shift *= 2 {
		p.requireKey(params.GaloisElementForRotation(shift), top)
	}
	p.requireKey(params.GaloisElementForComplexConjugation(), 1)
	p.down = p.prepare(t, enc, inheritedStripedDown(f, stride, slots), 1, inheritedDownScale(p))
	for shift := model * stride; shift < slots; shift *= 2 {
		p.collapse = append(p.collapse, shift)
		p.requireKey(params.GaloisElementForRotation(shift), 0)
	}
	delete(p.keyLevels, 1)
	p.preparationNS = time.Since(start).Nanoseconds()
	return plan
}

func (p *inheritedFFNPlan) project(t *testing.T, e *storiesFFNEvaluator, input *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	if p.stride == 1 {
		gate, _ := e.project(t, input)
		return gate
	}
	// The ordinary input has the same full-orbit phase; alter only a
	// view of the logical tag. Never mutate the shared ciphertext.
	view, meta := *input, *input.MetaData
	meta.LogDimensions = p.core.shape.dim
	view.MetaData = &meta
	rotated, err := e.eval.RotateNew(&view, p.stride)
	checkSignedCKKSError(t, err)
	product, err := e.eval.MulNew(&view, p.weights[0])
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.MulThenAdd(rotated, p.weights[1], product))
	tmp := ckks.NewCiphertext(p.core.params, 1, product.Level())
	for shift := 1; shift < p.stride; shift *= 2 {
		checkSignedCKKSError(t, e.eval.Rotate(product, shift, tmp))
		checkSignedCKKSError(t, e.eval.Add(product, tmp, product))
	}
	checkSignedCKKSError(t, e.eval.Rescale(product, product))
	return product
}

func inheritedDecode(t *testing.T, e *storiesFFNEvaluator, ct *rlwe.Ciphertext, full bool) []complex128 {
	t.Helper()
	out := e.decryptor.DecryptNew(ct)
	if full {
		out.LogDimensions = e.plan.params.LogMaxDimensions()
	}
	words := make([]complex128, 1<<out.LogDimensions.Cols)
	checkSignedCKKSError(t, e.enc.Decode(out, words))
	return words
}

func (p *inheritedFFNPlan) checkGate(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture,
	gate *rlwe.Ciphertext, row int) (maxError, garbage float64) {
	t.Helper()
	if gate.LogDimensions != p.core.shape.dim || !gate.IsNTT || gate.IsMontgomery || !gate.IsBatched ||
		gate.Level() != p.core.params.MaxLevel()-1 || gate.Degree() != 1 ||
		!gate.Scale.Equal(p.core.params.DefaultScale()) {
		t.Fatalf("%s row %d projection metadata %v", p.name, row, gate.MetaData)
	}
	words := inheritedDecode(t, e, gate, true)
	x := f.Inputs[row]
	reference := make([]complex128, len(words))
	for j := range f.W1 {
		if p.stride == 1 {
			for i, feature := range x {
				reference[j] += complex(feature, 0) * singleQueryColumn(f, j, i, 0, false)
			}
		} else {
			// This reference uses the row dot directly and never
			// consults the parity masks or the encrypted fold.
			for i := 0; i < p.stride; i++ {
				reference[j*p.stride+i] = complex(x[i], 0)*singleQueryColumn(f, j, i, 0, false) +
					complex(x[i+p.stride], 0)*singleQueryColumn(f, j, i+p.stride, 0, false)
			}
		}
	}
	for j, got := range words {
		var want complex128
		if p.stride == 1 {
			want = reference[j%p.core.shape.slots]
		} else {
			for i := 0; i < p.stride; i++ {
				want += reference[(j+i)%len(reference)]
			}
			if j%p.stride != 0 {
				garbage = max(garbage, cmplx.Abs(got))
			}
		}
		error := cmplx.Abs(want - got)
		if !storiesFinite(error) || error > 5e-4 {
			t.Fatalf("%s row %d gate word %d: got %v want %v abs %.8g", p.name, row, j, got, want, error)
		}
		maxError = max(maxError, error)
	}
	return
}

type inheritedFFNMeasurement struct {
	storiesFFNMeasurement
	InputSHA        string   `json:"input_sha256"`
	ProjectionError *float64 `json:"max_projection_error,omitempty"`
	Garbage         *float64 `json:"garbage_magnitude,omitempty"`
}

func (p *inheritedFFNPlan) run(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture,
	input *rlwe.Ciphertext, row, inputBytes int, fingerprint string, inspect bool) inheritedFFNMeasurement {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuBefore := signedCKKSProcessUsage(t)
	start := time.Now()
	gate := p.project(t, e, input)
	projected := time.Now()
	var projectionError, garbage *float64
	if inspect {
		v, w := p.checkGate(t, e, f, gate, row)
		projectionError, garbage = &v, &w
	}
	h := e.activate(t, gate, nil)
	activated := time.Now()
	out, realSpan := e.finish(t, h, f.ComplexStep)
	finished := time.Now()
	out, outputBytes := storiesRoundTrip(t, out)
	response := time.Now()
	plain := e.decryptor.DecryptNew(out)
	decrypted := time.Now()
	words := make([]complex128, 1<<out.LogDimensions.Cols)
	checkSignedCKKSError(t, e.enc.Decode(plain, words))
	released := make([]float64, len(f.W2))
	for j := range released {
		released[j] = real(words[j*p.stride])
	}
	end := time.Now()
	cpuAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)
	m := storiesFFNMeasurement{
		Rows: []int{row}, InputBytes: inputBytes, OutputBytes: outputBytes,
		ProjectionsNS: projected.Sub(start).Nanoseconds(), ActivationNS: activated.Sub(projected).Nanoseconds(),
		DownNS: finished.Sub(activated).Nanoseconds() - realSpan.Nanoseconds(), RealOutputNS: realSpan.Nanoseconds(),
		ResponseCodecNS: response.Sub(finished).Nanoseconds(), DecryptNS: decrypted.Sub(response).Nanoseconds(),
		DecodeNS: end.Sub(decrypted).Nanoseconds(), OnlineNS: finished.Sub(start).Nanoseconds(),
		CompleteNS: end.Sub(start).Nanoseconds(), AllocatedBytes: after.TotalAlloc - before.TotalAlloc,
		Allocations: after.Mallocs - before.Mallocs, GCCycles: after.NumGC - before.NumGC,
		UserCPUNS: cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano(), SystemCPUNS: cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano(),
		OutputDegree: out.Degree(), OutputLevel: out.Level(), OutputSlots: len(words),
		OutputLog2Scale: math.Log2(out.Scale.Float64()),
	}
	if !out.IsNTT || out.IsMontgomery || !out.IsBatched || m.OutputDegree != 1 || m.OutputLevel != 0 ||
		out.LogDimensions != p.core.shape.dim || !storiesFinite(m.OutputLog2Scale) ||
		math.Abs(m.OutputLog2Scale-float64(p.core.params.LogDefaultScale())) > 1e-6 {
		t.Fatalf("%s violates encrypted output contract: %v", p.name, out.MetaData)
	}
	if inspect && len(words) != p.core.params.MaxSlots() {
		words = inheritedDecode(t, e, out, true)
	}
	wanted := f.plain(row, true)
	for j, got := range words {
		k := (j / p.stride) % len(wanted)
		var want complex128
		if j%p.stride == 0 {
			want = complex(imag(wanted[k])/f.ComplexStep, 0)
		}
		error := cmplx.Abs(got - want)
		if !storiesFinite(error) || error > 5e-4 {
			t.Fatalf("%s row %d output word %d: got %v want %v abs %.8g", p.name, row, j, got, want, error)
		}
		m.MaxBackendError = max(m.MaxBackendError, error)
		if j%p.stride == 0 && j < len(released)*p.stride {
			expected := f.Expected[row][k]
			d := cmplx.Abs(complex(released[k]-expected, imag(got)))
			m.SquaredResidual += d * d
			m.ExpectedEnergy += expected * expected
		}
	}
	m.AggregateError = math.Sqrt(m.SquaredResidual / m.ExpectedEnergy)
	m.WorstRowError = math.Sqrt(m.SquaredResidual) / max(math.Sqrt(m.ExpectedEnergy), math.Ldexp(1, -20))
	if !storiesFinite(m.AggregateError) || !storiesFinite(m.WorstRowError) {
		t.Fatalf("%s row %d nonfinite model error", p.name, row)
	}
	return inheritedFFNMeasurement{storiesFFNMeasurement: m, InputSHA: fingerprint,
		ProjectionError: projectionError, Garbage: garbage}
}

func smallInheritedFFNFixture(t *testing.T) storiesFFNFixture {
	t.Helper()
	f := storiesCISmallFixture(t)
	rows := func(height, width, bias int) [][]float64 {
		values := make([][]float64, height)
		for j := range values {
			for i := 0; i < width; i++ {
				values[j] = append(values[j], float64(((j+bias)*(i+bias+1))%13-6)/16)
			}
		}
		return values
	}
	f.W1, f.W3, f.W2, f.Inputs = rows(11, 4, 1), rows(11, 4, 2), rows(4, 11, 3), rows(3, 4, 4)
	for i, x := range f.Inputs {
		g, u := storiesMatVec(f.W1, x), storiesMatVec(f.W3, x)
		for j := range g {
			g[j] *= u[j] / (1 + math.Exp(-g[j]))
		}
		f.Expected[i] = storiesMatVec(f.W2, g)
	}
	f.validate(t)
	return f
}

func TestBatch070InheritedToy(t *testing.T) {
	f := smallInheritedFFNFixture(t)
	p := storiesCIParameters(t, 8, ring.Standard)
	plans := []*inheritedFFNPlan{newInheritedDiagonal(t, &f, p), newInheritedStriped(t, &f, p)}
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	standard := newStoriesFFNEvaluator(t, plans[0].core, sk)
	striped := newStoriesFFNEvaluator(t, plans[1].core, sk)
	for row := range f.Inputs {
		in, err := standard.encryptor.EncryptNew(standard.input(t, &f, []int{row}))
		checkSignedCKKSError(t, err)
		plans[0].run(t, standard, &f, in, row, 0, "", true)
		m := plans[1].run(t, striped, &f, in, row, 0, "", true)
		if m.Garbage == nil || *m.Garbage == 0 {
			t.Fatal("the regression must exercise nonzero non-anchor slots")
		}
	}
}
