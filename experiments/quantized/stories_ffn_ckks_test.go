//go:build darwin || linux

package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"math"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"strconv"
	"strings"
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
	storiesDirect      = "standard"
	storiesPackedSplit = "packed-split"
	storiesFactored    = "packed-factored"
	storiesStep        = "complex-step"
	storiesStepReal    = "complex-step-real"
)

var storiesArms = []string{storiesDirect, storiesPackedSplit, storiesStep, storiesStepReal}

type storiesFFNFixture struct {
	W1             [][]float64  `json:"w1"`
	W3             [][]float64  `json:"w3"`
	W2             [][]float64  `json:"w2"`
	Chebyshev      []float64    `json:"chebyshev"`
	Antiderivative []float64    `json:"antiderivative"`
	GateScale      float64      `json:"gate_scale"`
	ComplexStep    float64      `json:"complex_step"`
	Inputs         [][]float64  `json:"inputs"`
	Expected       [][]float64  `json:"expected"`
	Splits         []string     `json:"splits"`
	RealFactors    [][2]float64 `json:"real_factors"`
	RealLeading    float64      `json:"real_leading"`
	ProfileHash    string       `json:"profile_sha256"`
	HoldoutHash    string       `json:"held_out_trace_sha256"`
	WarmupIndices  []int        `json:"warmup_indices"`
}

func storiesFinite(v float64) bool { return !math.IsNaN(v) && !math.IsInf(v, 0) }

func (f *storiesFFNFixture) validate(t *testing.T) {
	t.Helper()
	model, hidden := len(f.W2), len(f.W1)
	if model < 2 || bits.OnesCount(uint(model)) != 1 || hidden < model || len(f.W3) != hidden {
		t.Fatal("invalid packed FFN matrix geometry")
	}
	if len(f.Chebyshev) < 3 || len(f.Antiderivative) != len(f.Chebyshev)+1 ||
		!storiesFinite(f.GateScale) || f.GateScale <= 0 ||
		f.Chebyshev[1] != f.GateScale/2 {
		t.Fatal("invalid normalized SiLU approximation")
	}
	fraction, exponent := math.Frexp(f.ComplexStep)
	if fraction != 0.5 || exponent > 0 || exponent < -20 {
		t.Fatal("complex step must be dyadic with an integral Gaussian unprojection")
	}
	if len(f.Inputs) == 0 || len(f.Expected) != len(f.Inputs) || len(f.Splits) != len(f.Inputs) {
		t.Fatal("missing FFN reference rows or split")
	}
	for _, matrix := range []struct {
		rows [][]float64
		cols int
	}{{f.W1, model}, {f.W3, model}, {f.W2, hidden}, {f.Inputs, model}, {f.Expected, model},
		{[][]float64{f.Chebyshev}, len(f.Chebyshev)}, {[][]float64{f.Antiderivative}, len(f.Antiderivative)}} {
		for _, row := range matrix.rows {
			if len(row) != matrix.cols {
				t.Fatal("invalid FFN row width")
			}
			for _, value := range row {
				if !storiesFinite(value) {
					t.Fatal("nonfinite FFN fixture")
				}
			}
		}
	}
	for index, row := range f.Inputs {
		if strings.TrimSpace(f.Splits[index]) == "" {
			t.Fatal("empty FFN split")
		}
		inputGate, up := storiesMatVec(f.W1, row), storiesMatVec(f.W3, row)
		for i, gate := range inputGate {
			inputGate[i] = gate * up[i] / (1 + math.Exp(-gate))
		}
		for i, output := range storiesMatVec(f.W2, inputGate) {
			if !storiesFinite(output) || math.Abs(output-f.Expected[index][i]) > 2e-5 {
				t.Fatalf("FFN reference row %d coordinate %d does not agree with fixture", index, i)
			}
		}
	}
	for k, coefficient := range f.Chebyshev {
		expected := 0.0
		for j := k + 1; j < len(f.Antiderivative); j += 2 {
			factor := 2 * j
			if k == 0 {
				factor = j
			}
			expected += float64(factor) * f.Antiderivative[j]
		}
		if math.Abs(coefficient-expected) > 2e-12 {
			t.Fatalf("F derivative does not reproduce the gate polynomial at coefficient %d", k)
		}
	}
	if len(f.RealFactors) != 0 {
		if 2*len(f.RealFactors) != len(f.Chebyshev)-1 || !storiesFinite(f.RealLeading) || f.RealLeading == 0 {
			t.Fatal("invalid real factorization profile")
		}
		for index := range 17 {
			z := float64(index)/8 - 1
			value := f.RealLeading
			for _, factor := range f.RealFactors {
				value *= z*z + factor[0]*z + factor[1]
			}
			if !storiesFinite(value) ||
				math.Abs(value-real(storiesChebyshev(f.Chebyshev, complex(z, 0)))) > 1e-9 {
				t.Fatal("real factors do not reproduce the gate polynomial")
			}
		}
	}
}

func storiesMatVec(m [][]float64, x []float64) []float64 {
	out := make([]float64, len(m))
	for i, row := range m {
		for j, w := range row {
			out[i] += w * x[j]
		}
	}
	return out
}

func storiesChebyshev(c []float64, x complex128) complex128 {
	t0, t1 := complex(1, 0), x
	result := complex(c[0], 0) + complex(c[1], 0)*x
	for _, coefficient := range c[2:] {
		t0, t1 = t1, 2*x*t1-t0
		result += complex(coefficient, 0) * t1
	}
	return result
}

func (f *storiesFFNFixture) plain(row int, step bool) []complex128 {
	g, u := storiesMatVec(f.W1, f.Inputs[row]), storiesMatVec(f.W3, f.Inputs[row])
	h := make([]complex128, len(g))
	for j := range g {
		z := g[j] / f.GateScale
		if step {
			h[j] = storiesChebyshev(f.Antiderivative, complex(z, f.ComplexStep*u[j]))
		} else {
			h[j] = storiesChebyshev(f.Chebyshev, complex(z, 0)) * complex(u[j], 0)
		}
	}
	out := make([]complex128, len(f.W2))
	for i, weights := range f.W2 {
		for j, w := range weights {
			out[i] += complex(w, 0) * h[j]
		}
	}
	return out
}

type storiesShape struct {
	model, slots, batch int
	dim                 ring.Dimensions
}

func newStoriesShape(t *testing.T, f *storiesFFNFixture, batch int, p ckks.Parameters) storiesShape {
	t.Helper()
	padded := 1 << bits.Len(uint(len(f.W1)-1))
	if batch <= 0 || bits.OnesCount(uint(batch)) != 1 || padded > p.MaxSlots()/batch {
		t.Fatal("FFN needs a power-of-two batch fitting padded hidden features")
	}
	slots := padded * batch
	return storiesShape{model: len(f.W2), slots: slots, batch: batch,
		dim: ring.Dimensions{Cols: bits.TrailingZeros(uint(slots))}}
}

func (s storiesShape) set(ds lintrans.Diagonals[complex128], offset, feature int, weight complex128) {
	if weight == 0 {
		return
	}
	i := (offset * s.batch) & (s.slots - 1)
	if ds[i] == nil {
		ds[i] = make([]complex128, s.slots)
	}
	for lane := range s.batch {
		ds[i][feature*s.batch+lane] = weight
	}
}

// Duplicate the input feature group so one cyclic shift serves every output
// row that uses the same source column modulo the input feature count.
func (s storiesShape) project(f *storiesFFNFixture, arm string) []lintrans.Diagonals[complex128] {
	gate, up := lintrans.Diagonals[complex128]{}, lintrans.Diagonals[complex128]{}
	for j, row := range f.W1 {
		for i, a := range row {
			b := f.W3[j][i]
			offset := (i - j) & (s.model - 1)
			switch arm {
			case storiesDirect:
				s.set(gate, offset, j, complex(a/f.GateScale, 0))
				s.set(up, offset, j, complex(b, 0))
			case storiesPackedSplit, storiesFactored, storiesBlockedEight:
				s.set(gate, offset, j, complex(a/f.GateScale, b))
			default:
				s.set(gate, offset, j, complex(a/f.GateScale, f.ComplexStep*b))
			}
		}
	}
	if arm == storiesDirect {
		return []lintrans.Diagonals[complex128]{gate, up}
	}
	return []lintrans.Diagonals[complex128]{gate}
}

// Independently transform each 64-feature hidden block, then reduce the block
// dimension by rotations at the output level. Every block shares the same
// signed diagonal support.
func (s storiesShape) down(f *storiesFFNFixture, leading float64) lintrans.Diagonals[complex128] {
	ds := lintrans.Diagonals[complex128]{}
	for j, row := range f.W2 {
		for i, w := range row {
			block := i & ^(s.model - 1)
			s.set(ds, i-block-j, block+j, complex(leading*w, 0))
		}
	}
	return ds
}

func storiesPolynomial(f *storiesFFNFixture, arm string) bignum.Polynomial {
	c := f.Chebyshev
	if storiesComplexStepArm(arm) {
		c = f.Antiderivative
	}
	return bignum.NewPolynomial(bignum.Chebyshev, c, [2]float64{-1, 1})
}

func storiesComplexStepArm(arm string) bool {
	return arm == storiesStep || arm == storiesStepReal || arm == storiesStepRealBlockedEight
}

func storiesRequiredLevels(poly bignum.Polynomial, step bool) int {
	levels := bits.Len(uint(poly.Degree())) + 2 // W1, polynomial, W2
	if !step {
		levels++ // separate multiplication by the up projection
	}
	return levels
}

func storiesParameterChain(t *testing.T, f *storiesFFNFixture, logN, scaleLog, auxLog int) ckks.Parameters {
	t.Helper()
	levels := storiesRequiredLevels(storiesPolynomial(f, storiesDirect), false)
	logQ := make([]int, levels+1)
	logQ[0] = scaleLog + 13
	for i := 1; i < len(logQ); i++ {
		logQ[i] = scaleLog
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, RingType: ring.Standard, LogQ: logQ, LogP: []int{auxLog}, LogDefaultScale: scaleLog,
	})
	checkSignedCKKSError(t, err)
	return p
}

type storiesFFNPlan struct {
	arm                        string
	step                       bool
	params                     ckks.Parameters
	shape                      storiesShape
	poly                       bignum.Polynomial
	hLevel                     int
	gatedLevel                 int
	realFactors                [][2]float64
	blockedEight               storiesBlockedEightCoefficients
	blockedEightTrailingSquare float64
	projections                []lintrans.LinearTransformation
	down                       lintrans.LinearTransformation
	collapse                   []int
	keyLevels                  map[uint64]int
	preparationNS              int64
	preparedCoeffBytes         uint64
}

func newStoriesFFNPlan(t *testing.T, f *storiesFFNFixture, base ckks.Parameters, batch int, arm string, commonBasis bool) *storiesFFNPlan {
	t.Helper()
	begin := time.Now()
	step := storiesComplexStepArm(arm)
	poly := storiesPolynomial(f, arm)
	required := storiesRequiredLevels(poly, step)
	if arm == storiesFactored {
		if len(f.RealFactors) == 0 {
			t.Fatal("missing real factors")
		}
		hLevel, _ := storiesFactoredGeometry(base, base.MaxLevel()-1, base.DefaultScale(), len(f.RealFactors))
		required = base.MaxLevel() - hLevel + 1
	} else if arm == storiesBlockedEight || arm == storiesStepRealBlockedEight {
		required = storiesBlockedEightLevels
	}
	maxLevel := required
	if commonBasis {
		maxLevel = base.MaxLevel()
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: base.LogN(), RingType: ring.Standard, Q: base.Q()[:maxLevel+1],
		P: base.P(), LogDefaultScale: base.LogDefaultScale(),
	})
	checkSignedCKKSError(t, err)
	s := newStoriesShape(t, f, batch, p)
	plan := &storiesFFNPlan{arm: arm, step: step, params: p, shape: s, poly: poly,
		hLevel: 1, gatedLevel: 1 + maxLevel - required, keyLevels: map[uint64]int{}}
	enc := ckks.NewEncoder(p)
	q := p.Q()
	projectionScale := rlwe.NewScale(q[maxLevel])
	if arm == storiesPackedSplit || arm == storiesFactored || arm == storiesBlockedEight {
		// Conjugation gives double each coordinate. Doubling the metadata
		// scale returns both real branches to the default scale.
		projectionScale = projectionScale.Div(rlwe.NewScale(2))
	}
	for _, ds := range s.project(f, arm) {
		plan.projections = append(plan.projections, plan.prepare(t, enc, ds, maxLevel, projectionScale))
	}
	hScale := p.DefaultScale()
	leading := 1.0
	if arm == storiesFactored {
		plan.realFactors = f.RealFactors
		var hLevel int
		hLevel, hScale = storiesFactoredGeometry(p, maxLevel-1, hScale, len(f.RealFactors))
		if hLevel != plan.gatedLevel {
			t.Fatal("factored gate levels do not agree with the plan")
		}
		leading = f.RealLeading
	} else if arm == storiesBlockedEight || arm == storiesStepRealBlockedEight {
		coefficients := storiesBlockedEightPower(t, f.Chebyshev)
		plan.blockedEight = coefficients
		if step {
			plan.blockedEight = coefficients.antiderivativeOddFactor()
			plan.blockedEightTrailingSquare = coefficients.linear / 2
		}
		hScale = storiesBlockedEightGeometry(p, maxLevel-1, hScale, plan.blockedEight)
	} else if !step {
		hScale = hScale.Mul(hScale).Div(rlwe.NewScale(q[plan.hLevel+1]))
	}
	downScale := p.DefaultScale().Mul(rlwe.NewScale(q[plan.hLevel])).Div(hScale)
	plan.down = plan.prepare(t, enc, s.down(f, leading), plan.hLevel, downScale)
	for shift := s.model * s.batch; shift < s.slots; shift *= 2 {
		plan.collapse = append(plan.collapse, shift)
		plan.requireKey(p.GaloisElementForRotation(shift), 0)
	}
	switch arm {
	case storiesPackedSplit, storiesFactored, storiesBlockedEight:
		plan.requireKey(p.GaloisElementForComplexConjugation(), maxLevel-1)
	case storiesStepReal, storiesStepRealBlockedEight:
		plan.requireKey(p.GaloisElementForComplexConjugation(), plan.hLevel)
	}
	plan.preparationNS = time.Since(begin).Nanoseconds()
	return plan
}

func (p *storiesFFNPlan) requireKey(element uint64, level int) {
	p.keyLevels[element] = max(level, p.keyLevels[element])
}

func (p *storiesFFNPlan) prepare(t *testing.T, enc *ckks.Encoder, ds lintrans.Diagonals[complex128],
	level int, scale rlwe.Scale) lintrans.LinearTransformation {
	t.Helper()
	transform := lintrans.NewTransformation(p.params, lintrans.Parameters{
		DiagonalsIndexList: ds.DiagonalsIndexList(), LevelQ: level, LevelP: 0, Scale: scale,
		LogDimensions: p.shape.dim, LogBabyStepGiantStepRatio: 0,
	})
	checkSignedCKKSError(t, lintrans.Encode(enc, ds, transform))
	for _, element := range transform.GaloisElements(p.params) {
		p.requireKey(element, level)
	}
	p.preparedCoeffBytes += uint64(len(transform.Vec)*p.params.N()*(level+2)) * 8
	return transform
}

type storiesFFNEvaluator struct {
	plan      *storiesFFNPlan
	enc       *ckks.Encoder
	encryptor *rlwe.Encryptor
	decryptor *rlwe.Decryptor
	eval      *ckks.Evaluator
	linear    *lintrans.Evaluator
	poly      *polynomial.Evaluator
	keyNS     int64
	keyBytes  int64
	contextNS int64
}

func newStoriesFFNEvaluator(t *testing.T, p *storiesFFNPlan, sk *rlwe.SecretKey) *storiesFFNEvaluator {
	t.Helper()
	start := time.Now()
	params := p.params
	kgen := rlwe.NewKeyGenerator(params)
	if sk == nil {
		sk = kgen.GenSecretKeyNew()
	}
	relinLevel := params.MaxLevel() - 1
	relin := kgen.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &relinLevel})
	elements := make([]uint64, 0, len(p.keyLevels))
	for element := range p.keyLevels {
		elements = append(elements, element)
	}
	slices.Sort(elements)
	keys := make([]*rlwe.GaloisKey, 0, len(elements))
	for _, element := range elements {
		level := p.keyLevels[element]
		keys = append(keys, kgen.GenGaloisKeyNew(element, sk, rlwe.EvaluationKeyParameters{LevelQ: &level}))
	}
	bank := rlwe.NewMemEvaluationKeySet(relin, keys...)
	keyNS := time.Since(start).Nanoseconds()
	keyBytes, err := bank.WriteTo(io.Discard)
	checkSignedCKKSError(t, err)
	start = time.Now()
	eval := ckks.NewEvaluator(params, bank)
	result := &storiesFFNEvaluator{
		plan: p, enc: ckks.NewEncoder(params), encryptor: rlwe.NewEncryptor(params, sk),
		decryptor: rlwe.NewDecryptor(params, sk), eval: eval,
		linear: lintrans.NewEvaluator(eval), poly: polynomial.NewEvaluator(params, eval),
		keyNS: keyNS, keyBytes: keyBytes,
	}
	result.contextNS = time.Since(start).Nanoseconds()
	return result
}

func (e *storiesFFNEvaluator) input(t *testing.T, f *storiesFFNFixture, rows []int) *rlwe.Plaintext {
	t.Helper()
	s := e.plan.shape
	if len(rows) == 0 || len(rows) > s.batch {
		t.Fatal("invalid FFN request occupancy")
	}
	values := make([]float64, s.slots)
	for i := 0; i < s.slots/s.batch; i++ {
		for lane, row := range rows {
			values[i*s.batch+lane] = f.Inputs[row][i&(s.model-1)]
		}
	}
	plain := ckks.NewPlaintext(e.plan.params, e.plan.params.MaxLevel())
	plain.LogDimensions = s.dim
	checkSignedCKKSError(t, e.enc.Encode(values, plain))
	return plain
}

func (e *storiesFFNEvaluator) project(t *testing.T, ct *rlwe.Ciphertext) (gate, up *rlwe.Ciphertext) {
	t.Helper()
	p := e.plan
	branches, err := e.linear.EvaluateManyNew(ct, p.projections)
	checkSignedCKKSError(t, err)
	for _, branch := range branches {
		checkSignedCKKSError(t, e.eval.Rescale(branch, branch))
	}
	gate = branches[0]
	switch p.arm {
	case storiesDirect:
		up = branches[1]
	case storiesPackedSplit, storiesFactored, storiesBlockedEight:
		conjugate, err := e.eval.ConjugateNew(gate)
		checkSignedCKKSError(t, err)
		up, err = e.eval.SubNew(gate, conjugate)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, e.eval.Mul(up, complex(0, -1), up))
		checkSignedCKKSError(t, e.eval.Add(gate, conjugate, gate))
		gate.Scale = gate.Scale.Mul(rlwe.NewScale(2))
		up.Scale = up.Scale.Mul(rlwe.NewScale(2))
	}
	return
}

func (e *storiesFFNEvaluator) activate(t *testing.T, gate, up *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	p := e.plan
	var h *rlwe.Ciphertext
	if p.arm == storiesFactored {
		h = e.activateFactored(t, gate, up, p.realFactors)
	} else if p.arm == storiesBlockedEight {
		h = e.activateBlockedEight(t, gate, up)
	} else if p.arm == storiesStepRealBlockedEight {
		h = e.activateBlockedEight(t, gate, gate)
	} else {
		var err error
		h, err = e.poly.Evaluate(gate, p.poly, p.params.DefaultScale())
		checkSignedCKKSError(t, err)
		if !p.step {
			h, err = e.eval.MulRelinNew(h, up)
			checkSignedCKKSError(t, err)
			checkSignedCKKSError(t, e.eval.Rescale(h, h))
		}
	}
	if h.Level() != p.gatedLevel {
		t.Fatalf("actual %s gated level %d, planned %d", p.arm, h.Level(), p.gatedLevel)
	}
	if p.gatedLevel > p.hLevel {
		e.eval.DropLevel(h, p.gatedLevel-p.hLevel)
	}
	return h
}

func (e *storiesFFNEvaluator) finish(t *testing.T, h *rlwe.Ciphertext, step float64) (*rlwe.Ciphertext, time.Duration) {
	t.Helper()
	out, err := e.linear.EvaluateNew(h, e.plan.down)
	checkSignedCKKSError(t, err)
	var realSpan time.Duration
	if e.plan.arm == storiesStepReal || e.plan.arm == storiesStepRealBlockedEight {
		start := time.Now()
		// This projection commutes with the remaining additions and
		// rotations. Apply conjugation at the larger product scale to
		// avoid amplifying the low-level key-switch error by 1 / step.
		e.realOutput(t, out, step)
		realSpan = time.Since(start)
	}
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	for _, shift := range e.plan.collapse {
		rotated, err := e.eval.RotateNew(out, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, e.eval.Add(out, rotated, out))
	}
	return out, realSpan
}

func (e *storiesFFNEvaluator) realOutput(t *testing.T, ct *rlwe.Ciphertext, step float64) {
	t.Helper()
	c, err := e.eval.ConjugateNew(ct)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, e.eval.Sub(ct, c, ct))
	checkSignedCKKSError(t, e.eval.Mul(ct, complex(0, -1/(2*step)), ct))
}

func storiesRoundTrip(t *testing.T, ct *rlwe.Ciphertext) (*rlwe.Ciphertext, int) {
	t.Helper()
	data, err := ct.MarshalBinary()
	checkSignedCKKSError(t, err)
	var restored rlwe.Ciphertext
	checkSignedCKKSError(t, restored.UnmarshalBinary(data))
	return &restored, len(data)
}

type storiesFFNMeasurement struct {
	Rows            []int   `json:"rows"`
	EncodeNS        int64   `json:"encode_ns"`
	EncryptNS       int64   `json:"encrypt_ns"`
	RequestCodecNS  int64   `json:"request_codec_ns"`
	ProjectionsNS   int64   `json:"projections_ns"`
	ActivationNS    int64   `json:"activation_ns"`
	DownNS          int64   `json:"down_ns"`
	RealOutputNS    int64   `json:"real_output_ns"`
	ResponseCodecNS int64   `json:"response_codec_ns"`
	DecryptNS       int64   `json:"decrypt_ns"`
	DecodeNS        int64   `json:"decode_ns"`
	InputBytes      int     `json:"input_bytes"`
	OutputBytes     int     `json:"output_bytes"`
	AllocatedBytes  uint64  `json:"allocated_bytes"`
	Allocations     uint64  `json:"allocations"`
	GCCycles        uint32  `json:"gc_cycles"`
	UserCPUNS       int64   `json:"user_cpu_ns"`
	SystemCPUNS     int64   `json:"system_cpu_ns"`
	OnlineNS        int64   `json:"online_ns"`
	CompleteNS      int64   `json:"complete_ns"`
	OutputLevel     int     `json:"output_level"`
	OutputDegree    int     `json:"output_degree"`
	OutputSlots     int     `json:"output_slots"`
	OutputLog2Scale float64 `json:"output_log2_scale"`
	MaxBackendError float64 `json:"max_backend_error"`
	AggregateError  float64 `json:"aggregate_error"`
	WorstRowError   float64 `json:"worst_row_error"`
	SquaredResidual float64 `json:"squared_residual"`
	ExpectedEnergy  float64 `json:"expected_energy"`
}

func (e *storiesFFNEvaluator) run(t *testing.T, f *storiesFFNFixture, rows []int) storiesFFNMeasurement {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuBefore := signedCKKSProcessUsage(t)
	started := time.Now()
	input := e.input(t, f, rows)
	encoded := time.Now()
	ct, err := e.encryptor.EncryptNew(input)
	checkSignedCKKSError(t, err)
	encrypted := time.Now()
	ct, inputBytes := storiesRoundTrip(t, ct)
	request := time.Now()
	gate, up := e.project(t, ct)
	projected := time.Now()
	h := e.activate(t, gate, up)
	activated := time.Now()
	result, realSpan := e.finish(t, h, f.ComplexStep)
	released := time.Now()
	result, outputBytes := storiesRoundTrip(t, result)
	response := time.Now()
	plain := e.decryptor.DecryptNew(result)
	decrypted := time.Now()
	words := make([]complex128, e.plan.shape.slots)
	checkSignedCKKSError(t, e.enc.Decode(plain, words))
	output := make([][]complex128, len(rows))
	for lane := range rows {
		output[lane] = make([]complex128, e.plan.shape.model)
		for feature := range output[lane] {
			z := words[feature*e.plan.shape.batch+lane]
			if e.plan.arm == storiesStep {
				z = complex(imag(z)/f.ComplexStep, 0)
			}
			output[lane][feature] = z
		}
	}
	decoded := time.Now()
	cpuAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)
	m := storiesFFNMeasurement{
		Rows: slices.Clone(rows), EncodeNS: encoded.Sub(started).Nanoseconds(),
		EncryptNS: encrypted.Sub(encoded).Nanoseconds(), RequestCodecNS: request.Sub(encrypted).Nanoseconds(),
		ProjectionsNS: projected.Sub(request).Nanoseconds(), ActivationNS: activated.Sub(projected).Nanoseconds(),
		DownNS: released.Sub(activated).Nanoseconds() - realSpan.Nanoseconds(), RealOutputNS: realSpan.Nanoseconds(),
		ResponseCodecNS: response.Sub(released).Nanoseconds(), DecryptNS: decrypted.Sub(response).Nanoseconds(),
		DecodeNS: decoded.Sub(decrypted).Nanoseconds(), InputBytes: inputBytes, OutputBytes: outputBytes,
		AllocatedBytes: after.TotalAlloc - before.TotalAlloc, Allocations: after.Mallocs - before.Mallocs,
		GCCycles: after.NumGC - before.NumGC, UserCPUNS: cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano(),
		SystemCPUNS: cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano(),
		OnlineNS:    released.Sub(request).Nanoseconds(), CompleteNS: decoded.Sub(started).Nanoseconds(),
		OutputLevel: result.Level(), OutputDegree: result.Degree(), OutputSlots: 1 << result.LogDimensions.Cols,
		OutputLog2Scale: math.Log2(result.Scale.Float64()),
	}
	if !result.IsNTT || result.IsMontgomery || !result.IsBatched || result.Degree() != 1 ||
		result.Level() != 0 || result.LogDimensions != e.plan.shape.dim ||
		!storiesFinite(m.OutputLog2Scale) || math.Abs(m.OutputLog2Scale-float64(e.plan.params.LogDefaultScale())) > 1e-6 {
		t.Fatalf("%s FFN output violates level, degree, scale or slot contract: %v", e.plan.arm, result.MetaData)
	}
	for i, row := range rows {
		expected := f.plain(row, e.plan.step)
		rowSquared, rowEnergy := 0.0, 0.0
		for j, got := range output[i] {
			raw := words[j*e.plan.shape.batch+i]
			wanted := expected[j]
			backendError := cmplx.Abs(raw - wanted)
			if e.plan.step {
				wanted = complex(imag(wanted)/f.ComplexStep, 0)
				if e.plan.arm == storiesStep {
					backendError = max(cmplx.Abs(got-wanted), backendError)
				} else {
					backendError = cmplx.Abs(got - wanted)
				}
			}
			if !storiesFinite(backendError) || !storiesFinite(real(raw)) || !storiesFinite(imag(raw)) {
				t.Fatalf("%s FFN has nonfinite numerical output", e.plan.arm)
			}
			m.MaxBackendError = max(m.MaxBackendError, backendError)
			difference := cmplx.Abs(got - complex(f.Expected[row][j], 0))
			rowSquared += difference * difference
			rowEnergy += f.Expected[row][j] * f.Expected[row][j]
		}
		m.SquaredResidual += rowSquared
		m.ExpectedEnergy += rowEnergy
		m.WorstRowError = max(m.WorstRowError, math.Sqrt(rowSquared)/max(math.Sqrt(rowEnergy), math.Ldexp(1, -20)))
	}
	m.AggregateError = math.Sqrt(m.SquaredResidual / m.ExpectedEnergy)
	if !storiesFinite(m.AggregateError) || !storiesFinite(m.WorstRowError) || m.MaxBackendError > 5e-4 {
		t.Fatalf("%s FFN failed backend correspondence at rows %v, max residual %.9g", e.plan.arm, rows, m.MaxBackendError)
	}
	return m
}

func storiesReadFixture(t *testing.T, path string) (storiesFFNFixture, string) {
	t.Helper()
	data, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	var fixture storiesFFNFixture
	checkSignedCKKSError(t, json.Unmarshal(data, &fixture))
	fixture.validate(t)
	h := sha256.Sum256(data)
	return fixture, hex.EncodeToString(h[:])
}

func storiesEnvInt(t *testing.T, name string, fallback int) int {
	t.Helper()
	if text := os.Getenv(name); text != "" {
		value, err := strconv.Atoi(text)
		if err != nil || value <= 0 {
			t.Fatalf("%s must be a positive integer", name)
		}
		return value
	}
	return fallback
}

func storiesFixtureArms(f *storiesFFNFixture) []string {
	if len(f.RealFactors) != 0 {
		return []string{storiesDirect, storiesPackedSplit, storiesFactored, storiesStep, storiesStepReal}
	}
	return storiesArms
}

func TestStoriesFFNCKKS(t *testing.T) {
	path := os.Getenv("MOLLU_STORIES_FFN_FIXTURE")
	if path == "" {
		t.Skip("set MOLLU_STORIES_FFN_FIXTURE to the captured Stories FFN fixture")
	}
	f, hash := storiesReadFixture(t, path)
	if slices.Compare([]int{len(f.W2), len(f.W1)}, []int{64, 172}) != 0 {
		t.Fatal("expected Stories260K FFN geometry")
	}
	batch := storiesEnvInt(t, "MOLLU_STORIES_FFN_QUERIES", 32)
	base := storiesParameterChain(t, &f, storiesEnvInt(t, "MOLLU_STORIES_FFN_LOGN", 14),
		storiesEnvInt(t, "MOLLU_STORIES_FFN_SCALE_LOG", 34),
		storiesEnvInt(t, "MOLLU_STORIES_FFN_AUX_LOG", 52))
	arms := storiesFixtureArms(&f)
	if arm := os.Getenv("MOLLU_STORIES_FFN_ARM"); arm != "" {
		if !slices.Contains(arms, arm) && arm != storiesBlockedEight && arm != storiesStepRealBlockedEight {
			t.Fatal("unknown Stories FFN arm")
		}
		arms = []string{arm}
	}
	order := []string{}
	splitRows := map[string][]int{}
	for i, split := range f.Splits {
		if len(splitRows[split]) == 0 {
			order = append(order, split)
		}
		splitRows[split] = append(splitRows[split], i)
	}
	t.Logf("fixture SHA256 %s, N %d, batch %d, SiLU degree %d", hash, base.N(), batch, len(f.Chebyshev)-1)
	for _, arm := range arms {
		t.Run(arm, func(t *testing.T) {
			p := newStoriesFFNPlan(t, &f, base, batch, arm, os.Getenv("MOLLU_STORIES_FFN_PREFIX") != "1")
			e := newStoriesFFNEvaluator(t, p, nil)
			t.Logf("Q=%v P=%v, %d Galois keys, %d serialized bank bytes", p.params.Q(), p.params.P(), len(p.keyLevels), e.keyBytes)
			for _, split := range order {
				squared, energy, worst, backend := 0.0, 0.0, 0.0, 0.0
				for rows := range slices.Chunk(splitRows[split], batch) {
					result := e.run(t, &f, rows)
					squared += result.SquaredResidual
					energy += result.ExpectedEnergy
					worst = max(worst, result.WorstRowError)
					backend = max(backend, result.MaxBackendError)
				}
				aggregate := math.Sqrt(squared / energy)
				t.Logf("%s %d rows: aggregate %.9g, worst row %.9g, backend max %.9g", split, len(splitRows[split]), aggregate, worst, backend)
				if !storiesFinite(aggregate) || aggregate > 0.05 || worst > 0.15 {
					t.Errorf("full pretrained FFN %s accuracy missed the frozen output contract", split)
				}
			}
		})
	}
}

type storiesTimingBlock struct {
	KeyBlock     int                     `json:"key_block"`
	Position     int                     `json:"position"`
	Arm          string                  `json:"arm"`
	KeygenNS     int64                   `json:"arm_keygen_ns"`
	ContextNS    int64                   `json:"context_ns"`
	KeyBankBytes int64                   `json:"serialized_key_bank_bytes"`
	Warmup       storiesFFNMeasurement   `json:"warmup"`
	Samples      []storiesFFNMeasurement `json:"samples"`
}

var storiesTimingOrder = [][]string{
	{storiesDirect, storiesPackedSplit, storiesStepReal, storiesFactored, storiesStep},
	{storiesStep, storiesFactored, storiesStepReal, storiesPackedSplit, storiesDirect},
	{storiesFactored, storiesStep, storiesPackedSplit, storiesStepReal, storiesDirect},
	{storiesDirect, storiesStepReal, storiesPackedSplit, storiesStep, storiesFactored},
}

var storiesDegreeEightTimingOrder = [][]string{
	{storiesDirect, storiesPackedSplit, storiesBlockedEight, storiesFactored, storiesStepReal, storiesStep},
	{storiesStep, storiesStepReal, storiesFactored, storiesBlockedEight, storiesPackedSplit, storiesDirect},
	{storiesFactored, storiesStep, storiesPackedSplit, storiesStepReal, storiesDirect, storiesBlockedEight},
	{storiesBlockedEight, storiesDirect, storiesStepReal, storiesPackedSplit, storiesStep, storiesFactored},
}

var storiesMatchedBlockedTimingOrder = [][]string{
	{storiesBlockedEight, storiesStepReal, storiesStepRealBlockedEight},
	{storiesStepRealBlockedEight, storiesStepReal, storiesBlockedEight},
	{storiesStepReal, storiesBlockedEight, storiesStepRealBlockedEight},
	{storiesStepRealBlockedEight, storiesBlockedEight, storiesStepReal},
}

func storiesTimingRows(t *testing.T, f *storiesFFNFixture, arms []string, batch int, order [][]string) []int {
	t.Helper()
	needed := batch * 2 * len(order)
	var held []int
	for i, split := range f.Splits {
		if split == "held_out" {
			held = append(held, i)
		}
	}
	if len(held) != needed || len(f.WarmupIndices) != batch {
		t.Fatalf("timing requires %d held-out rows and %d disjoint warmup rows", needed, batch)
	}
	for _, hash := range []string{f.ProfileHash, f.HoldoutHash} {
		if len(hash) != 2*sha256.Size {
			t.Fatal("timing profile and holdout hashes must be supplied")
		}
		if _, err := hex.DecodeString(hash); err != nil {
			t.Fatal("timing profile or holdout hash is malformed")
		}
	}
	seen := map[int]bool{}
	for _, i := range f.WarmupIndices {
		if i < 0 || i >= len(f.Splits) || f.Splits[i] != "calibration" || seen[i] {
			t.Fatal("timing warmup rows must be distinct calibration rows")
		}
		seen[i] = true
	}
	for _, blockOrder := range order {
		sorted := slices.Clone(blockOrder)
		slices.Sort(sorted)
		if !slices.Equal(sorted, arms) {
			t.Fatal("timing order must use each arm once")
		}
	}
	return held
}

func (p *storiesFFNPlan) manifest() map[string]any {
	diagonals := make([]int, len(p.projections))
	bsgs := make([]int, len(p.projections))
	for i, tt := range p.projections {
		diagonals[i], bsgs[i] = len(tt.Vec), tt.N1
	}
	record := map[string]any{
		"q": p.params.Q(), "p": p.params.P(), "xs": p.params.Xs(), "xe": p.params.Xe(),
		"degree": p.poly.Degree(), "input_level": p.params.MaxLevel(), "gate_natural_level": p.gatedLevel,
		"gate_level_after_drop": p.hLevel, "output_level": 0,
		"preparation_ns": p.preparationNS, "public_diagonal_coefficient_bytes": p.preparedCoeffBytes,
		"galois_key_levels": p.keyLevels, "relinearization_key_level": p.params.MaxLevel() - 1,
		"input_diagonals": diagonals, "input_bsgs_baby_sizes": bsgs,
		"down_diagonals": len(p.down.Vec), "down_bsgs_baby_size": p.down.N1, "collapse_rotations": p.collapse,
		"real_quadratics": len(p.realFactors),
	}
	if p.arm == storiesBlockedEight || p.arm == storiesStepRealBlockedEight {
		record["blocked_eight_activation"] = map[string]int{
			"multiplications": 4, "rescale_calls": 5, "critical_depth": 4,
		}
	}
	return record
}

func TestStoriesFFNCKKSComparison(t *testing.T) {
	runStoriesFFNCKKSComparison(t, storiesTimingOrder, false)
}

func TestStoriesFFNCKKSDegreeEightComparison(t *testing.T) {
	runStoriesFFNCKKSComparison(t, storiesDegreeEightTimingOrder, true)
}

func TestStoriesFFNCKKSMatchedBlockedComparison(t *testing.T) {
	runStoriesFFNCKKSComparison(t, storiesMatchedBlockedTimingOrder, true)
}

func runStoriesFFNCKKSComparison(t *testing.T, order [][]string, degreeEight bool) {
	t.Helper()
	path, dest := os.Getenv("MOLLU_STORIES_FFN_FIXTURE"), os.Getenv("MOLLU_STORIES_FFN_RECEIPT")
	if dest == "" {
		t.Skip("set MOLLU_STORIES_FFN_RECEIPT to an unused timing receipt path")
	}
	if path == "" || runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("comparison requires a frozen fixture and GOMAXPROCS=1")
	}
	started := time.Now()
	f, hash := storiesReadFixture(t, path)
	if len(f.W2) != 64 || len(f.W1) != 172 {
		t.Fatal("timing comparison requires the actual Stories260K FFN geometry")
	}
	const batch, logN, scaleLog, auxLog = 32, 14, 34, 52
	arms := slices.Clone(order[0])
	if degreeEight {
		if len(f.Chebyshev) != 9 || len(f.RealFactors) != 4 || os.Getenv("MOLLU_STORIES_FFN_PREFIX") != "1" {
			t.Fatal("degree-eight comparison requires a degree-eight fixture, four real factors and shortest prefixes")
		}
	}
	keyBlocks := len(order)
	slices.Sort(arms)
	held := storiesTimingRows(t, &f, arms, batch, order)
	base := storiesParameterChain(t, &f, logN, scaleLog, auxLog)
	wantQ := []uint64{140737488486401, 17179967489, 17179672577, 17180262401, 17180295169, 17180393473, 17179410433, 17180557313}
	if !slices.Equal(base.Q(), wantQ) || !slices.Equal(base.P(), []uint64{4503599627763713}) {
		t.Fatal("timing parameters differ from the precision-qualified ordered basis")
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	binary, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	executableHash := sha256.Sum256(binary)
	commonBasis := os.Getenv("MOLLU_STORIES_FFN_PREFIX") != "1"
	file, err := os.OpenFile(dest, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	checkSignedCKKSError(t, err)
	plans := map[string]*storiesFFNPlan{}
	manifests := map[string]any{}
	blocks := make([]*storiesTimingBlock, 0, keyBlocks*len(arms))
	var secretNS []int64
	completed := false
	defer func() {
		peak := int64(signedCKKSProcessUsage(t).Maxrss)
		if runtime.GOOS == "linux" {
			peak *= 1024
		}
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		err := encoder.Encode(map[string]any{
			"schema": "mollu/stories-ffn-ckks-comparison/v1", "completed": completed,
			"fixture_sha256": hash, "profile_sha256": f.ProfileHash, "holdout_sha256": f.HoldoutHash,
			"executable_sha256":      hex.EncodeToString(executableHash[:]),
			"declared_source_sha256": os.Getenv("MOLLU_STORIES_FFN_SOURCE_SHA256"),
			"n":                      base.N(), "queries": batch, "slots": 256 * batch, "go_version": runtime.Version(),
			"goos": runtime.GOOS, "goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
			"gogc_environment": os.Getenv("GOGC"), "gomemlimit_environment": os.Getenv("GOMEMLIMIT"),
			"comparison_policy":                 map[bool]string{true: "common-ordered-basis", false: "arm-specific-prefix"}[commonBasis],
			"per_block_shared_secret_keygen_ns": secretNS, "arm_order": order,
			"warmup_rows": f.WarmupIndices, "steps": 2, "key_blocks": keyBlocks,
			"process_peak_rss_bytes": peak, "started_at": started.UTC(), "finished_at": time.Now().UTC(),
			"gate_scale": f.GateScale, "complex_step": f.ComplexStep, "output_log2_scale": scaleLog,
			"output_contract":  "64 real outputs per query; aggregate relative error <=0.05 and worst-row relative error <=0.15",
			"sample_scope":     "input packing and encode, encrypt, native serialize/parse request, projections, activation, down projection including optional real extraction, native serialize/parse reply, decrypt, decode and release",
			"statistics_scope": "Go process alloc/GC and user/system CPU deltas over complete sample; peak RSS through setup, all keys and evaluations",
			"profile_setup":    manifests, "blocks": blocks,
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, closeErr)
	}()
	for _, arm := range arms {
		plan := newStoriesFFNPlan(t, &f, base, batch, arm, commonBasis)
		plans[arm], manifests[arm] = plan, plan.manifest()
	}
	for keyBlock, blockOrder := range order {
		t0 := time.Now()
		sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
		secretNS = append(secretNS, time.Since(t0).Nanoseconds())
		for position, arm := range blockOrder {
			e := newStoriesFFNEvaluator(t, plans[arm], sk)
			block := &storiesTimingBlock{KeyBlock: keyBlock, Position: position, Arm: arm,
				KeygenNS: e.keyNS, ContextNS: e.contextNS, KeyBankBytes: e.keyBytes}
			blocks = append(blocks, block)
			block.Warmup = e.run(t, &f, f.WarmupIndices)
			if block.Warmup.AggregateError > 0.05 || block.Warmup.WorstRowError > 0.15 {
				t.Fatalf("%s missed warmup accuracy", arm)
			}
			for step := range 2 {
				start := (2*keyBlock + step) * batch
				m := e.run(t, &f, held[start:start+batch])
				block.Samples = append(block.Samples, m)
				if m.WorstRowError > 0.15 {
					t.Fatalf("%s key %d sample %d missed worst-row accuracy", arm, keyBlock, step)
				}
			}
		}
	}
	for _, arm := range arms {
		squared, energy, maxRow := 0.0, 0.0, 0.0
		for _, b := range blocks {
			if b.Arm == arm {
				for _, sample := range b.Samples {
					squared += sample.SquaredResidual
					energy += sample.ExpectedEnergy
					maxRow = max(maxRow, sample.WorstRowError)
				}
			}
		}
		aggregate := math.Sqrt(squared / energy)
		t.Logf("%s aggregate %.9g, worst row %.9g", arm, aggregate, maxRow)
		if !storiesFinite(aggregate) || aggregate > 0.05 {
			t.Fatalf("%s missed the held-out cohort aggregate accuracy gate", arm)
		}
	}
	completed = true
}

func TestStoriesFFNCKKSSmall(t *testing.T) {
	f := storiesFFNFixture{
		W1:             [][]float64{{0.25, -0.5}, {-0.125, 0.375}, {0.2, 0.1}},
		W3:             [][]float64{{0.5, -0.125}, {0.75, 0.25}, {-0.3, 0.25}},
		W2:             [][]float64{{0.25, 0.5, -0.5}, {-0.125, 0.1, 0.3}},
		Chebyshev:      []float64{0.11842, 0.5, 0.11556, 0, -0.00282},
		Antiderivative: []float64{0.125, 0.06064, 0.125, 0.01973, 0, -0.000282},
		RealLeading:    -0.02256,
		RealFactors: [][2]float64{
			{4.083135286664314, 5.427639588622341},
			{-4.083135286664315, -0.0003266704828940492},
		},
		GateScale: 1, ComplexStep: math.Ldexp(1, -6),
		Inputs: [][]float64{{0.5, 0.25}, {0.25, -1}, {-0.75, 0.5}},
		Splits: []string{"fixture", "fixture", "fixture"},
	}
	for _, row := range f.Inputs {
		g, u := storiesMatVec(f.W1, row), storiesMatVec(f.W3, row)
		for i := range g {
			g[i] *= u[i] / (1 + math.Exp(-g[i]))
		}
		f.Expected = append(f.Expected, storiesMatVec(f.W2, g))
	}
	f.validate(t)
	base := storiesParameterChain(t, &f, 10, 34, 52)
	sk := rlwe.NewKeyGenerator(base).GenSecretKeyNew()
	for _, arm := range storiesFixtureArms(&f) {
		t.Run(arm, func(t *testing.T) {
			p := newStoriesFFNPlan(t, &f, base, 4, arm, true)
			result := newStoriesFFNEvaluator(t, p, sk).run(t, &f, []int{0, 1, 2})
			t.Logf("maximum backend residual %.9g", result.MaxBackendError)
			if result.WorstRowError > 0.02 {
				t.Fatalf("small polynomial fixture has excessive approximation error: %.9g", result.WorstRowError)
			}
		})
	}
}
