package refresh

import (
	"math/big"
	"os"
	"os/exec"
	"runtime"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const pipelineLayoutReportEnv = "MOLLU_PIPELINE_LAYOUT_REPORT"

type layoutPilotGroup struct {
	Members []int  `json:"indices"`
	Product string `json:"product_decimal"`
	Bits    int    `json:"integer_bit_length"`
}

type layoutPilotAccuracy struct {
	Arm      string           `json:"layout"`
	Accuracy pipelineAccuracy `json:"output_accuracy"`
	Failure  string           `json:"failure,omitempty"`
}

type layoutPilotBlock struct {
	Draw       int                    `json:"independent_key_draw"`
	Input      string                 `json:"pre_trace_sha256"`
	SharedRows int                    `json:"identical_rows_per_rotation"`
	UnionRows  int                    `json:"issued_rows_per_rotation"`
	Timing     []tracePairMeasurement `json:"timing"`
	Out        []layoutPilotAccuracy  `json:"one_p_suffix_projection_checks"`
	PeakRSS    int64                  `json:"peak_process_rss_bytes"`
}

type layoutPilotReport struct {
	Revision      string                        `json:"compiled_source_revision"`
	Go            string                        `json:"go_version"`
	Threads       int                           `json:"gomaxprocs"`
	MemLimit      string                        `json:"gomemlimit"`
	OS            string                        `json:"goos"`
	Arch          string                        `json:"goarch"`
	LogN          int                           `json:"log_n"`
	LogSlots      int                           `json:"log_slots"`
	Groups        map[string][]layoutPilotGroup `json:"groups"`
	Bases         map[string]pipelineBasis      `json:"exact_bases"`
	Blocks        []layoutPilotBlock            `json:"key_blocks"`
	LimbPerSwitch int                           `json:"limb_transforms_per_switch_model"`
	Selected      string                        `json:"selected_layout"`
}

func pilotLayoutBlock(t *testing.T, p pipelineProfile, draw int) layoutPilotBlock {
	t.Helper()
	one := p.one.BootstrappingParameters
	f := newAsymmetricFixture(t, p.one.ResidualParameters)
	denseOne, denseTwo := asymmetricExtend(one, f.main), asymmetricExtend(p.two, f.main)
	sparse := asymmetricExtend(p.two, f.sparse)
	aggregate, _, _ := prepareAggregateReturn(t, p.two, sparse, denseTwo)
	kgen := rlwe.NewKeyGenerator(one)
	use := p.plan.galoisDependencies()
	var elements []uint64
	for g := range use {
		elements = append(elements, g)
	}
	slices.Sort(elements)
	keys := rlwe.NewMemEvaluationKeySet(kgen.GenRelinearizationKeyNew(denseOne), kgen.GenGaloisKeysNew(elements, denseOne)...)
	ready, err := p.plan.bind(keys)
	pipeline := minimalPipeline{must(t, ready, err), f.lowKey, newSparseReturnKernel(p.two, p.scale()), aggregate, nil, p.logSlots}
	clear, original := asymmetricInput(t, p.one.ResidualParameters, f, p.logSlots)
	common, _ := pipeline.raise(t, original)
	want := clearApply(p.shape, clear)
	if common.Level() != one.MaxLevel() || common.Degree() != 1 || !common.IsNTT || common.IsMontgomery ||
		common.LogSlots() != p.logSlots || !common.Scale.Equal(rlwe.NewScale(1<<47)) {
		t.Fatal("incompatible shared pre-Trace state")
	}
	names := [2]string{pipelineContiguous, pipelineIndexed}
	a, b := p.layout(t, names[0]), p.layout(t, names[1])
	banks := make([]prefixKeyBank, len(p.gals))
	for i, g := range p.gals {
		banks[i] = makeIndexedPrefixBank(t, p.two.Parameters, denseTwo, inverseTraceSecret(t, p.two, denseTwo, g), a, b)
	}
	report := layoutPilotBlock{Draw: draw, Input: traceFingerprint(t, common), UnionRows: len(banks[0].rows)}
	report.SharedRows = len(a) + len(b) - report.UnionRows
	paths := [2]*pipelineTrace{preparePipelineTrace(t, p, banks, a), preparePipelineTrace(t, p, banks, b)}
	runtime.GC()
	for _, path := range paths {
		path.run(t, common)
	}
	for pair := range 2 {
		first := (draw + pair) % 2
		for position, arm := range []int{first, 1 - first} {
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			start := time.Now()
			paths[arm].run(t, common)
			elapsed := time.Since(start).Nanoseconds()
			runtime.ReadMemStats(&after)
			report.Timing = append(report.Timing, tracePairMeasurement{draw, pair, position, names[arm], report.Input,
				elapsed, after.TotalAlloc - before.TotalAlloc, after.NumGC - before.NumGC})
		}
	}
	report.PeakRSS = processPeakRSS(t)
	if traceFingerprint(t, common) != report.Input {
		t.Fatal("timed Trace mutated the common input")
	}
	for i, path := range paths {
		got, _ := pipeline.finish(t, path.normalized)
		metrics, err := pipelineAccuracyOf(t, one, f.main, got, want, p.logSlots)
		row := layoutPilotAccuracy{Arm: names[i], Accuracy: metrics}
		if err != nil {
			if metrics.Max <= asymmetricTolerance || !asymmetricFinite(metrics.Max) || !asymmetricFinite(metrics.RMS) {
				t.Fatalf("malformed %s pilot: %v", row.Arm, err)
			}
			row.Failure = err.Error()
		}
		report.Out = append(report.Out, row)
	}
	return report
}

func layoutMedian(values []float64) float64 {
	slices.Sort(values)
	middle := len(values) / 2
	if len(values)%2 == 1 {
		return values[middle]
	}
	return (values[middle-1] + values[middle]) / 2
}

func pickPilotLayout(t testing.TB, blocks []layoutPilotBlock) string {
	t.Helper()
	count := map[string]int{}
	var ratios, perDraw []float64
	for _, draw := range blocks {
		for _, out := range draw.Out {
			if out.Failure == "" {
				count[out.Arm]++
			}
		}
		var local []float64
		for i := 0; i < len(draw.Timing); i += 2 {
			a, b := draw.Timing[i], draw.Timing[i+1]
			if a.Position != 0 || b.Position != 1 || a.Pair != b.Pair || a.Arm == b.Arm ||
				a.Input != draw.Input || b.Input != draw.Input || a.Elapsed <= 0 || b.Elapsed <= 0 {
				t.Fatal("invalid pilot pairing")
			}
			if a.Arm == pipelineIndexed {
				a, b = b, a
			}
			local = append(local, float64(b.Elapsed)/float64(a.Elapsed))
		}
		ratios = append(ratios, local...)
		perDraw = append(perDraw, layoutMedian(local))
	}
	g := count[pipelineContiguous] == len(blocks)
	n := count[pipelineIndexed] == len(blocks)
	if !g && !n {
		t.Fatal("neither layout qualified across all exploratory draws")
	}
	if !n {
		return pipelineContiguous
	}
	if !g {
		return pipelineIndexed
	}
	// Relative improvement is signed by the comparator named in the protocol.
	if elapsed := layoutMedian(ratios); elapsed >= 1/0.97 &&
		!slices.ContainsFunc(perDraw, func(v float64) bool { return v <= 1 }) {
		return pipelineContiguous
	}
	return pipelineIndexed
}

func TestMinimalPipelineLayout(t *testing.T) {
	path := os.Getenv(pipelineLayoutReportEnv)
	if path == "" {
		t.Skip("set MOLLU_PIPELINE_LAYOUT_REPORT for the full-ring layout pilot")
	}
	p := newPipelineProfile(t, 15, 7, true)
	head, err := exec.Command("git", "rev-parse", "HEAD").Output()
	report := layoutPilotReport{
		Revision: strings.TrimSpace(string(must(t, head, err))), Go: runtime.Version(), Threads: runtime.GOMAXPROCS(0),
		MemLimit: os.Getenv("GOMEMLIMIT"), OS: runtime.GOOS, Arch: runtime.GOARCH, LogN: 15, LogSlots: 7,
		Groups: make(map[string][]layoutPilotGroup), Bases: p.bases(false), LimbPerSwitch: 304,
	}
	defer func() { pipelineWriteJSON(t, path, report) }()
	for _, name := range []string{pipelineContiguous, pipelineIndexed} {
		for _, g := range p.layout(t, name) {
			members := slices.Clone(g.members())
			prod := big.NewInt(1)
			for _, i := range members {
				prod.Mul(prod, new(big.Int).SetUint64(p.two.Q()[i]))
			}
			report.Groups[name] = append(report.Groups[name], layoutPilotGroup{members, prod.String(), prod.BitLen()})
		}
	}
	for i := range 2 {
		report.Blocks = append(report.Blocks, pilotLayoutBlock(t, p, i))
		runtime.GC()
	}
	report.Selected = pickPilotLayout(t, report.Blocks)
	t.Logf("frozen objective selected %s", report.Selected)
}
