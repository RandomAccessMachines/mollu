//go:build darwin || linux

package quantized

import (
	"math"
	"math/bits"
	"math/cmplx"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type oddStrideTerm struct {
	baby int
	mask ringqp.Poly
}

type oddStrideGroup struct {
	giant int
	terms []oddStrideTerm
}

type oddStrideFFN struct {
	*inheritedFFNPlan
	anchor, width int
	release       ring.Dimensions
	diagonalScale rlwe.Scale
	babies        []int
	groups        []oddStrideGroup
}

func newOddStrideFFN(t *testing.T, f *storiesFFNFixture, control *inheritedFFNPlan) *oddStrideFFN {
	t.Helper()
	start := time.Now()
	params := control.core.params
	model, slots := len(f.W2), params.MaxSlots()
	half, anchor := model/2, model/2+1
	if model < 4 || bits.OnesCount(uint(model)) != 1 || len(f.W1[0]) != model ||
		((len(f.W1)+model-1)/model)*model*anchor > slots {
		t.Fatal("odd-stride FFN groups do not fit")
	}
	c := storiesBlockedEightPower(t, f.Chebyshev)
	core := &storiesFFNPlan{params: params, shape: storiesShape{model: model, slots: slots, dim: params.LogMaxDimensions(), batch: 1},
		arm: storiesStepRealBlockedEight, step: true, hLevel: 1, gatedLevel: 1, keyLevels: map[uint64]int{},
		blockedEight: c.antiderivativeOddFactor(), blockedEightTrailingSquare: c.linear / 2}
	plan := &oddStrideFFN{inheritedFFNPlan: &inheritedFFNPlan{name: "odd_stride", core: core, stride: half},
		anchor: anchor, width: min(16, half), release: control.core.shape.dim, diagonalScale: inheritedDownScale(core)}
	enc := ckks.NewEncoder(params)
	top := params.MaxLevel()
	var weights [2][]complex128
	for i := range weights {
		weights[i] = make([]complex128, slots)
		plan.weights[i] = ckks.NewPlaintext(params, top)
		plan.weights[i].Scale = rlwe.NewScale(params.Q()[top])
	}
	for j := range f.W1 {
		for i := 0; i < half; i++ {
			s := anchor*j + i
			weights[0][s] = singleQueryColumn(f, j, s%model, 0, false)
			weights[1][s] = singleQueryColumn(f, j, (s+half)%model, 0, false)
		}
	}
	for i := range weights {
		checkSignedCKKSError(t, enc.Encode(weights[i], plan.weights[i]))
	}
	core.preparedCoeffBytes += uint64(2*params.N()*params.QCount()) * 8
	for shift := 1; shift <= half; shift *= 2 {
		core.requireKey(params.GaloisElementForRotation(shift), top)
	}
	core.requireKey(params.GaloisElementForComplexConjugation(), 1)
	plan.prepareDown(t, f, enc)
	for shift := model; shift < slots; shift *= 2 {
		core.collapse = append(core.collapse, shift)
		core.requireKey(params.GaloisElementForRotation(shift), 0)
	}
	core.preparationNS = time.Since(start).Nanoseconds()
	return plan
}

func (p *oddStrideFFN) prepareDown(t *testing.T, f *storiesFFNFixture, enc *ckks.Encoder) {
	t.Helper()
	params := p.core.params
	model, slots := p.core.shape.model, params.MaxSlots()
	shifted := lintrans.Diagonals[complex128]{}
	offsets := map[int][]int{}
	babies := map[int]bool{}
	for k, row := range f.W2 {
		destIndex := p.anchor * k % model
		for j, weight := range row {
			if weight == 0 {
				continue
			}
			logical := j%model - destIndex
			baby := p.anchor * (logical & (p.width - 1))
			shift := p.anchor * logical
			giant := shift - baby
			if shifted[shift] == nil {
				shifted[shift] = make([]complex128, slots)
				offsets[giant] = append(offsets[giant], baby)
				babies[baby] = true
			}
			destSlot := p.anchor * (j/model*model + destIndex)
			shifted[shift][(destSlot+giant)&(slots-1)] = complex(weight, 0)
		}
	}
	encoded := lintrans.NewTransformation(params, lintrans.Parameters{
		DiagonalsIndexList: shifted.DiagonalsIndexList(), LevelQ: 1, LevelP: 0, Scale: p.diagonalScale,
		LogDimensions: p.core.shape.dim, LogBabyStepGiantStepRatio: -1,
	})
	checkSignedCKKSError(t, lintrans.Encode(enc, shifted, encoded))
	for giant, steps := range offsets {
		group := oddStrideGroup{giant: giant}
		slices.Sort(steps)
		for _, baby := range steps {
			group.terms = append(group.terms, oddStrideTerm{baby, encoded.Vec[(baby+giant)&(slots-1)]})
		}
		p.groups = append(p.groups, group)
		if giant != 0 {
			p.core.requireKey(params.GaloisElementForRotation(giant), 1)
		}
	}
	slices.SortFunc(p.groups, func(a, b oddStrideGroup) int { return a.giant - b.giant })
	for baby := range babies {
		p.babies = append(p.babies, baby)
		if baby != 0 {
			p.core.requireKey(params.GaloisElementForRotation(baby), 1)
		}
	}
	slices.Sort(p.babies)
	p.core.preparedCoeffBytes += uint64(len(shifted)*params.N()*3) * 8
}

// Use the arbitrary-pair lazy BSGS reduction from experiments/ckks, with
// the pairs fixed by the logical stride coordinate. Output is at product scale.
func (p *oddStrideFFN) downProduct(t *testing.T, eval *ckks.Evaluator, pool *rlwe.BufferPool, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	const qLevel, pLevel = 1, 0
	params := p.core.params
	if in.Degree() != 1 || in.Level() != qLevel || in.LogDimensions != p.core.shape.dim || !in.IsBatched || !in.IsNTT || in.IsMontgomery {
		t.Fatal("odd-stride W2 input has the wrong level or representation")
	}
	qp := params.RingQP().AtLevel(qLevel, pLevel)
	getPair := func() *rlwe.Element[ringqp.Poly] {
		return &rlwe.Element[ringqp.Poly]{Value: []ringqp.Poly{*pool.GetBuffPolyQP(), *pool.GetBuffPolyQP()}, MetaData: in.MetaData}
	}
	putPair := func(pair *rlwe.Element[ringqp.Poly]) {
		for i := range pair.Value {
			pool.RecycleBuffPolyQP(&pair.Value[i])
		}
	}
	decomposition := pool.GetBuffDecompQP(*params.GetRLWEParameters(), qLevel, pLevel)
	defer pool.RecycleBuffDecompQP(decomposition)
	eval.DecomposeNTT(qLevel, pLevel, pLevel+1, in.Value[1], true, decomposition)
	rotated := make(map[int]*rlwe.Element[ringqp.Poly], len(p.babies))
	for _, step := range p.babies {
		pair := getPair()
		defer putPair(pair)
		if step == 0 {
			for i, v := range pair.Value {
				qp.RingQ.MulScalarBigint(in.Value[i], qp.RingP.ModulusAtLevel[pLevel], v.Q)
				v.P.Zero()
			}
		} else {
			checkSignedCKKSError(t, eval.AutomorphismHoistedLazy(qLevel, in, decomposition, params.GaloisElementForRotation(step), pair))
		}
		rotated[step] = pair
	}
	inner, switched, outer, total := getPair(), getPair(), getPair(), getPair()
	defer putPair(inner)
	defer putPair(switched)
	defer putPair(outer)
	defer putPair(total)
	for k, group := range p.groups {
		for j, term := range group.terms {
			baby := rotated[term.baby]
			for i, v := range inner.Value {
				if j == 0 {
					qp.MulCoeffsMontgomery(term.mask, baby.Value[i], v)
				} else {
					qp.MulCoeffsMontgomeryThenAdd(term.mask, baby.Value[i], v)
				}
			}
		}
		current := inner
		if group.giant != 0 {
			gal := params.GaloisElementForRotation(group.giant)
			key, err := eval.CheckAndGetGaloisKey(gal)
			checkSignedCKKSError(t, err)
			if key.LevelQ() < qLevel || key.LevelP() != pLevel {
				t.Fatal("odd-stride W2 rotation key has incompatible basis")
			}
			mask := inner.Value[1]
			eval.ModDownQPtoQNTT(qLevel, pLevel, mask.Q, mask.P, mask.Q)
			checkSignedCKKSError(t, eval.GadgetProductLazy(qLevel, mask.Q, &key.GadgetCiphertext, switched))
			qp.Add(switched.Value[0], inner.Value[0], switched.Value[0])
			index := eval.AutomorphismIndex(gal)
			for i, v := range outer.Value {
				qp.AutomorphismNTTWithIndex(switched.Value[i], index, v)
			}
			current = outer
		}
		for i, v := range total.Value {
			if k == 0 {
				v.CopyLvl(qLevel, pLevel, current.Value[i])
			} else {
				qp.Add(v, current.Value[i], v)
			}
		}
	}
	out := ckks.NewCiphertext(params, 1, qLevel)
	*out.MetaData = *in.MetaData
	out.Scale = in.Scale.Mul(p.diagonalScale)
	eval.ModDown(qLevel, pLevel, total, out)
	return out
}

func (p *oddStrideFFN) checkProjection(t *testing.T, e *storiesFFNEvaluator, f *storiesFFNFixture, ct *rlwe.Ciphertext, row int) (float64, float64) {
	t.Helper()
	if ct.Degree() != 1 || ct.Level() != e.plan.params.MaxLevel()-1 || ct.LogDimensions != e.plan.shape.dim ||
		!ct.IsBatched || !ct.IsNTT || ct.IsMontgomery || !ct.Scale.Equal(e.plan.params.DefaultScale()) {
		t.Fatal("odd-stride projection metadata changed")
	}
	got := inheritedDecode(t, e, ct, true)
	partial := make([]complex128, len(got))
	x := f.Inputs[row]
	for j := range f.W1 {
		want := complex(0, 0)
		for i, v := range x {
			term := complex(v, 0) * singleQueryColumn(f, j, i, 0, false)
			want += term
			cell := (i - j*p.anchor) & (p.stride - 1)
			partial[j*p.anchor+cell] += term
		}
		if d := cmplx.Abs(got[j*p.anchor] - want); !storiesFinite(d) || d > 5e-4 {
			t.Fatalf("odd-stride row %d anchor %d error %g", row, j, d)
		}
	}
	var largest, garbage float64
	for s, word := range got {
		var want complex128
		for i := 0; i < p.stride; i++ {
			want += partial[(s+i)&(len(got)-1)]
		}
		d := cmplx.Abs(word - want)
		if !storiesFinite(d) || d > 5e-4 {
			t.Fatalf("odd-stride row %d slot %d projection error %g", row, s, d)
		}
		largest = max(largest, d)
		if s%p.anchor != 0 {
			garbage = max(garbage, cmplx.Abs(word))
		}
	}
	return largest, garbage
}

func (p *oddStrideFFN) run(t *testing.T, e *storiesFFNEvaluator, pool *rlwe.BufferPool, f *storiesFFNFixture,
	in *rlwe.Ciphertext, row, inBytes int, fingerprint string, inspect bool) inheritedFFNMeasurement {
	t.Helper()
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpuBefore := signedCKKSProcessUsage(t)
	start := time.Now()
	gate := p.project(t, e, in)
	projected := time.Now()
	var projection, garbage *float64
	if inspect {
		a, b := p.checkProjection(t, e, f, gate, row)
		projection, garbage = &a, &b
	}
	h := e.activate(t, gate, nil)
	activated := time.Now()
	out := p.downProduct(t, e.eval, pool, h)
	realStart := time.Now()
	e.realOutput(t, out, f.ComplexStep)
	realTime := time.Since(realStart)
	checkSignedCKKSError(t, e.eval.Rescale(out, out))
	for _, shift := range p.core.collapse {
		rotated, err := e.eval.RotateNew(out, shift)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, e.eval.Add(out, rotated, out))
	}
	out.LogDimensions = p.release
	finished := time.Now()
	out, outBytes := storiesRoundTrip(t, out)
	response := time.Now()
	pt := e.decryptor.DecryptNew(out)
	decrypted := time.Now()
	words := make([]complex128, 1<<out.LogDimensions.Cols)
	checkSignedCKKSError(t, e.enc.Decode(pt, words))
	released := make([]float64, p.core.shape.model)
	for k := range released {
		released[k] = real(words[k])
	}
	end := time.Now()
	cpuAfter := signedCKKSProcessUsage(t)
	runtime.ReadMemStats(&after)
	m := storiesFFNMeasurement{
		Rows: []int{row}, InputBytes: inBytes, OutputBytes: outBytes,
		ProjectionsNS: projected.Sub(start).Nanoseconds(), ActivationNS: activated.Sub(projected).Nanoseconds(),
		DownNS: finished.Sub(activated).Nanoseconds() - realTime.Nanoseconds(), RealOutputNS: realTime.Nanoseconds(),
		ResponseCodecNS: response.Sub(finished).Nanoseconds(), DecryptNS: decrypted.Sub(response).Nanoseconds(),
		DecodeNS: end.Sub(decrypted).Nanoseconds(), OnlineNS: finished.Sub(start).Nanoseconds(),
		CompleteNS: end.Sub(start).Nanoseconds(), AllocatedBytes: after.TotalAlloc - before.TotalAlloc,
		Allocations: after.Mallocs - before.Mallocs, GCCycles: after.NumGC - before.NumGC,
		UserCPUNS: cpuAfter.Utime.Nano() - cpuBefore.Utime.Nano(), SystemCPUNS: cpuAfter.Stime.Nano() - cpuBefore.Stime.Nano(),
		OutputDegree: out.Degree(), OutputLevel: out.Level(), OutputSlots: len(words), OutputLog2Scale: math.Log2(out.Scale.Float64()),
	}
	if out.Degree() != 1 || out.Level() != 0 || !out.IsBatched || !out.IsNTT || out.IsMontgomery || out.LogDimensions != p.release ||
		!storiesFinite(m.OutputLog2Scale) || math.Abs(m.OutputLog2Scale-float64(e.plan.params.LogDefaultScale())) > 1e-6 {
		t.Fatalf("ordinary release metadata changed: %v", out.MetaData)
	}
	wanted := f.plain(row, true)
	checkWord := func(s int, got complex128) {
		k := s % len(wanted)
		d := cmplx.Abs(got - complex(imag(wanted[k])/f.ComplexStep, 0))
		if !storiesFinite(d) || d > 5e-4 {
			t.Fatalf("odd-stride row %d output slot %d error %.8g", row, s, d)
		}
		m.MaxBackendError = max(m.MaxBackendError, d)
	}
	for s, got := range words {
		checkWord(s, got)
		if s < len(released) {
			d := cmplx.Abs(complex(released[s]-f.Expected[row][s], imag(got)))
			m.SquaredResidual += d * d
			m.ExpectedEnergy += f.Expected[row][s] * f.Expected[row][s]
		}
	}
	if inspect {
		pt.LogDimensions = p.core.shape.dim
		full := make([]complex128, e.plan.params.MaxSlots())
		checkSignedCKKSError(t, e.enc.Decode(pt, full))
		for s, got := range full {
			checkWord(s, got)
		}
	}
	m.AggregateError = math.Sqrt(m.SquaredResidual / m.ExpectedEnergy)
	m.WorstRowError = math.Sqrt(m.SquaredResidual) / max(math.Sqrt(m.ExpectedEnergy), math.Ldexp(1, -20))
	if !storiesFinite(m.AggregateError) || !storiesFinite(m.WorstRowError) {
		t.Fatal("nonfinite original-model error")
	}
	return inheritedFFNMeasurement{m, fingerprint, projection, garbage}
}

func TestBatch072OddStrideToy(t *testing.T) {
	f := smallInheritedFFNFixture(t)
	params := storiesCIParameters(t, 8, ring.Standard)
	control := newInheritedDiagonal(t, &f, params)
	plan := newOddStrideFFN(t, &f, control)
	sk := rlwe.NewKeyGenerator(params).GenSecretKeyNew()
	a, b := newStoriesFFNEvaluator(t, control.core, sk), newStoriesFFNEvaluator(t, plan.core, sk)
	qp := params.RingQP().AtLevel(1, 0)
	pool := rlwe.NewPool(&qp)
	for row := range f.Inputs {
		in, bytes, digest := inheritedFFNInput(t, &f, row, a)
		control.run(t, a, &f, in, row, bytes, digest, true)
		plan.run(t, b, pool, &f, in, row, bytes, digest, true)
		inheritedFFNVerifyInput(t, in, bytes, digest)
	}
}
