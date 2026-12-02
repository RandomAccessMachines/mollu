package refresh

import (
	"fmt"
	"math"
	"math/big"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	pipelineNative     = "native"
	pipelineGrouped    = "grouped"
	pipelineCrossed    = "one-p-return-grouped-trace"
	pipelineMixedOne   = "one-p-return-mixed-trace"
	pipelineMixedTwo   = "two-p-return-mixed-trace"
	pipelineContiguous = "contiguous"
	pipelineIndexed    = "indexed"
)

type pipelineProfile struct {
	one      bootstrapping.Parameters
	two      ckks.Parameters
	shape    diagonals
	plan     *minimalSuffixPlan
	gals     []uint64
	logSlots int
}

func newPipelineProfile(t testing.TB, logN, logSlots int, grouped bool) pipelineProfile {
	t.Helper()
	asymmetricValidate(t, logN, asymmetricBases[3].p)
	one := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	var two ckks.Parameters
	if grouped {
		two = asymmetricParameters(t, logN, logSlots, asymmetricBases[3].p).BootstrappingParameters
	}
	p := one.BootstrappingParameters
	shape := projection(1<<logSlots, []int{0, 1 << (logSlots - 1)}, p.EncodingPrecision())
	app, err := encodeTransform(p, shape, 3, p.MaxLevelP(), logSlots, rlwe.NewScale(p.Q()[3]))
	app = must(t, app, err)
	plan, err := prepareMinimalSuffix(one, app)
	return pipelineProfile{one, two, shape, must(t, plan, err), rlwe.GaloisElementsForTrace(p, logSlots), logSlots}
}

func (p pipelineProfile) layout(t testing.TB, which string) []groupedIndices {
	t.Helper()
	switch which {
	case pipelineIndexed:
		return noncontiguous35Groups()
	case pipelineContiguous:
		return intervalGroups(t, groupEnds(t, p.two.Parameters, "greedy"))
	default:
		t.Fatalf("unknown grouped Trace layout %q", which)
		return nil
	}
}

func (p pipelineProfile) returnParams(arm string) ckks.Parameters {
	if arm == pipelineGrouped || arm == pipelineMixedTwo {
		return p.two
	}
	return p.one.BootstrappingParameters
}

func (p pipelineProfile) scale() float64 {
	return p.plan.mod1.ScalingFactor().Float64() / p.plan.mod1.MessageRatio()
}

type pipelineTrace struct {
	path        *tracePath
	normalized  *rlwe.Ciphertext
	inverse     *big.Int
	limbScratch int64
	nativeFirst *rlwe.Evaluator
	firstGalois uint64
}

func preparePipelineTrace(t testing.TB, p pipelineProfile, banks []prefixKeyBank, layout []groupedIndices) *pipelineTrace {
	t.Helper()
	if len(banks) != len(p.gals) || len(layout) != 14 {
		t.Fatal("grouped Trace plan is incomplete")
	}
	path := makeTracePath(t, "grouped", "deployment", p.two, p.gals, layout, banks, nil)
	out := ckks.NewCiphertext(p.two, 1, p.two.MaxLevel())
	q, qp := p.two.QCount(), p.two.QCount()+p.two.PCount()
	// The exact switch owns two Q polys and three QP polys. Its digit
	// views alias them. Three separate ciphertexts own another six Q polys.
	limbs := 2*q + 3*qp + 6*q
	return &pipelineTrace{path: path, normalized: out, inverse: traceScale(p.two.RingQ(), 1<<p.logSlots),
		limbScratch: int64(limbs * p.two.N() * 8)}
}

func (trace *pipelineTrace) run(t testing.TB, in *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	if trace.nativeFirst == nil {
		trace.path.run(t, in, trace.normalized, trace.inverse)
		return trace.normalized
	}
	trace.normalizeMixed(in)
	q := trace.path.params.RingQ()
	for step := range len(trace.path.gals) + 1 {
		rot := trace.mixedRotation(t, step)
		for j := range trace.normalized.Value {
			q.Add(trace.normalized.Value[j], rot.Value[j], trace.normalized.Value[j])
		}
	}
	return trace.normalized
}

type pipelineStage struct {
	Name string `json:"name"`
	NS   int64  `json:"ns"`
}

type pipelineCycle struct {
	Stages    []pipelineStage  `json:"stages"`
	Projected *rlwe.Ciphertext `json:"-"`
	Source    *rlwe.Ciphertext `json:"-"`
}

type minimalPipeline struct {
	suffix    *minimalSuffix
	low       *rlwe.EvaluationKey
	kernel    *sparseReturnKernel
	aggregate sparseReturnRow
	trace     *pipelineTrace
	logSlots  int
}

func (p *minimalPipeline) raise(t testing.TB, in *rlwe.Ciphertext) (*rlwe.Ciphertext, [3]pipelineStage) {
	t.Helper()
	start := time.Now()
	scaled, _, err := p.suffix.scaleDown(in)
	scaled = must(t, scaled, err)
	scale := pipelineStage{"scale_down", time.Since(start).Nanoseconds()}
	start = time.Now()
	if err = p.suffix.eval.ApplyEvaluationKey(scaled, p.low, scaled); err != nil {
		t.Fatal(err)
	}
	low := pipelineStage{"dense_to_sparse", time.Since(start).Nanoseconds()}
	start = time.Now()
	raised, err := p.kernel.run(scaled, []sparseReturnRow{p.aggregate})
	raised = must(t, raised, err)
	return raised, [3]pipelineStage{scale, low, {"aggregate_return", time.Since(start).Nanoseconds()}}
}

func (p *minimalPipeline) cycle(t testing.TB, prev *rlwe.Ciphertext) pipelineCycle {
	t.Helper()
	var stages [9]pipelineStage
	start := time.Now()
	// Preserve the original encrypted input and each published output.
	// The level drop in cycle two keeps its incoming message scale.
	in := prev.CopyNew()
	in.Resize(1, 0)
	stages[0] = pipelineStage{"copy_and_drop", time.Since(start).Nanoseconds()}
	raised, raise := p.raise(t, in)
	copy(stages[1:4], raise[:])
	start = time.Now()
	if p.trace == nil {
		if err := p.suffix.eval.Trace(raised, p.logSlots, raised); err != nil {
			t.Fatal(err)
		}
	} else {
		raised = p.trace.run(t, raised)
	}
	stages[4] = pipelineStage{"trace", time.Since(start).Nanoseconds()}
	projected, suffixStages := p.finish(t, raised)
	copy(stages[5:], suffixStages[:])
	return pipelineCycle{stages[:], projected, prev}
}

func (p *minimalPipeline) finish(t testing.TB, raised *rlwe.Ciphertext) (*rlwe.Ciphertext, [4]pipelineStage) {
	t.Helper()
	var stages [4]pipelineStage
	start := time.Now()
	re, im, err := p.suffix.coeffsToSlots(raised)
	re = must(t, re, err)
	if im != nil {
		t.Fatal("expected sparse repacking during CoeffsToSlots")
	}
	stages[0] = pipelineStage{"coeffs_to_slots", time.Since(start).Nanoseconds()}
	start = time.Now()
	re, err = p.suffix.evalMod(re)
	re = must(t, re, err)
	stages[1] = pipelineStage{"eval_mod", time.Since(start).Nanoseconds()}
	start = time.Now()
	refreshed, err := p.suffix.slotsToCoeffs(re, nil)
	refreshed = must(t, refreshed, err)
	stages[2] = pipelineStage{"slots_to_coeffs", time.Since(start).Nanoseconds()}
	start = time.Now()
	projected, err := p.suffix.project(refreshed)
	projected = must(t, projected, err)
	stages[3] = pipelineStage{"application", time.Since(start).Nanoseconds()}
	return projected, stages
}

type pipelineAccuracy struct {
	prefixComplexError
	Imag        float64 `json:"max_imaginary_error"`
	Level       int     `json:"level"`
	Degree      int     `json:"degree"`
	LogSlots    int     `json:"log_slots"`
	Rows        int     `json:"log_rows"`
	Scale       float64 `json:"scale"`
	NTT         bool    `json:"ntt"`
	Montgomery  bool    `json:"montgomery"`
	Batched     bool    `json:"batched"`
	BitReversed bool    `json:"bit_reversed"`
}

func pipelineProjectedMetadata(ct *rlwe.Ciphertext, p ckks.Parameters, logSlots int) error {
	if ct == nil || ct.MetaData == nil || ct.Level() != 2 || ct.Degree() != 1 ||
		ct.LogDimensions != (ring.Dimensions{Cols: logSlots}) || !ct.IsBatched ||
		!ct.IsNTT || ct.IsMontgomery || ct.IsBitReversed || ct.Scale.Mod != nil ||
		ct.Scale.Float64() <= 0 || !asymmetricFinite(ct.Scale.Float64()) ||
		math.Abs(math.Log2(ct.Scale.Float64())-31) > 1e-9 {
		return fmt.Errorf("invalid projected ciphertext metadata")
	}
	for _, part := range ct.Value {
		if part.N() != p.N() || part.Level() != 2 {
			return fmt.Errorf("invalid projected residue dimensions")
		}
	}
	return nil
}

func pipelineAccuracyOf(t testing.TB, p ckks.Parameters, key *rlwe.SecretKey, ct *rlwe.Ciphertext, want []complex128, logSlots int) (pipelineAccuracy, error) {
	t.Helper()
	if err := pipelineProjectedMetadata(ct, p, logSlots); err != nil {
		return pipelineAccuracy{}, err
	}
	got, err := decodeAsymmetric(p, key, ct, logSlots, ct.Scale)
	if err != nil {
		return pipelineAccuracy{}, err
	}
	e, err := prefixSlotErrors(got, want, asymmetricTolerance)
	if e == nil {
		return pipelineAccuracy{}, err
	}
	imaginary := 0.0
	for i := range got {
		imaginary = max(imaginary, math.Abs(imag(got[i]-want[i])))
	}
	return pipelineAccuracy{*e, imaginary, ct.Level(), ct.Degree(), ct.LogSlots(), ct.LogDimensions.Rows,
		ct.Scale.Float64(), ct.IsNTT, ct.IsMontgomery, ct.IsBatched, ct.IsBitReversed}, err
}

func pipelineReturnEndpoints(t testing.TB, p ckks.Parameters) []int {
	t.Helper()
	if p.PCount() == 1 {
		return sparseReturnSingletons(p)
	}
	return groupEnds(t, p.Parameters, "greedy")
}

func prepareAggregateReturn(t testing.TB, p ckks.Parameters, sparse, dense *rlwe.SecretKey) (sparseReturnRow, int64, int64) {
	t.Helper()
	start := time.Now()
	r := p.RingQP()
	sum := sparseReturnRow{r.NewPoly(), r.NewPoly()}
	var aggregation int64
	streamSparseReturnRows(t, p, sparse, dense, pipelineReturnEndpoints(t, p), func(row sparseReturnRow) {
		a := time.Now()
		for j := range row {
			r.Add(sum[j], row[j], sum[j])
		}
		aggregation += time.Since(a).Nanoseconds()
	})
	return sum, time.Since(start).Nanoseconds() - aggregation, aggregation
}

func pipelineRange(start, end int) []int {
	members := make([]int, end-start)
	for i := range members {
		members[i] = start + i
	}
	return members
}

func pipelinePartition(ends []int) [][]int {
	var rows [][]int
	start := 0
	for _, end := range ends {
		rows = append(rows, pipelineRange(start, end))
		start = end
	}
	return rows
}

func pipelineGroupMembers(layout []groupedIndices) [][]int {
	rows := make([][]int, len(layout))
	for i, group := range layout {
		rows[i] = slices.Clone(group.members())
	}
	return rows
}
