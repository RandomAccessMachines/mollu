package refresh

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"slices"
	"strconv"
	"strings"
	"syscall"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
)

const (
	sparseCampaignTolerance = 2e-4
	campaignInputCount      = 5
)

type sparseCutEvidence struct {
	Cut        string      `json:"cut_after_factors"`
	Mode       string      `json:"mode"`
	Cost       sparseCosts `json:"modeled_costs"`
	MaxEqual   float64     `json:"max_equal_level_error"`
	MaxRaw     float64     `json:"max_retained_level_error"`
	RawScale   float64     `json:"retained_scale"`
	EqualScale float64     `json:"equal_scale"`
	Passes     bool        `json:"within_sampled_tolerance"`
}

type sparseTraceEvidence struct {
	Mode       string            `json:"mode"`
	InputIndex int               `json:"input_index"`
	InputMax   float64           `json:"input_max_complex_magnitude"`
	ClearRowL1 float64           `json:"clear_suffix_max_row_l1_in_mod_units"`
	Trace      sparseCalibration `json:"trace"`
}

type sparseTiming struct {
	Scope        string  `json:"scope"`
	Cut          string  `json:"cut_after_factors"`
	Mode         string  `json:"mode"`
	Repetition   int     `json:"repetition"`
	Position     int     `json:"position"`
	Input        int     `json:"input_index"`
	OutputLevel  int     `json:"output_level"`
	OutputScale  float64 `json:"output_scale"`
	Elapsed      int64   `json:"wall_ns"`
	Prefix       int64   `json:"prefix_ns"`
	Reduction    int64   `json:"evalmod_ns"`
	Suffix       int64   `json:"suffix_ns"`
	Allocated    uint64  `json:"allocated_bytes"`
	GCs          uint32  `json:"gc_cycles_overlap"`
	MaxSlotError float64 `json:"max_complex_slot_error"`
}

type sparseShapeEvidence struct {
	ShapeName         string                `json:"shape"`
	ProjectionOffsets []int                 `json:"projection_offsets"`
	ChosenCut         string                `json:"chosen_public_cut_minimum_3_levels"`
	Cuts              []sparseCutEvidence   `json:"all_cuts"`
	Traces            []sparseTraceEvidence `json:"separate_cut_calibration"`
	Timings           []sparseTiming        `json:"interleaved_samples"`
	NativeMaxError    float64               `json:"native_bootstrap_max_error_before_projection"`
	NativePeriodicity float64               `json:"native_widened_periodicity_error"`
}

type sparseKeyEvidence struct {
	GaloisID uint64 `json:"galois_id"`
	LevelQ   int    `json:"level_q"`
	LevelP   int    `json:"level_p"`
	Bytes    int    `json:"serialized_bytes"`
}

type sparseEvidence struct {
	Source                 string                `json:"source"`
	GoVersion              string                `json:"go_version"`
	GOOS                   string                `json:"goos"`
	GOARCH                 string                `json:"goarch"`
	GOMAXPROCS             int                   `json:"gomaxprocs"`
	N                      int                   `json:"ring_degree"`
	Slots                  int                   `json:"application_slots"`
	WidenedSlots           int                   `json:"evalmod_slots"`
	ResidualQ              []uint64              `json:"residual_q"`
	ResidualP              []uint64              `json:"residual_p"`
	BootstrapQ             []uint64              `json:"bootstrap_q"`
	BootstrapP             []uint64              `json:"bootstrap_p"`
	BootstrapLogQP         float64               `json:"bootstrap_log_qp"`
	SecretDistribution     string                `json:"secret_distribution"`
	BootstrapDefaultSecret string                `json:"bootstrap_declared_default_secret_unused"`
	ErrorDistribution      string                `json:"error_distribution"`
	EphemeralWeight        int                   `json:"ephemeral_hamming_weight"`
	Scale                  float64               `json:"default_scale"`
	EvalModScale           float64               `json:"evalmod_scale"`
	EvalModStartingLevel   int                   `json:"evalmod_start"`
	EvalModK               float64               `json:"evalmod_k"`
	MessageRatio           float64               `json:"evalmod_message_ratio"`
	PackedInputLevel       int                   `json:"input_level"`
	CommonOutputLevel      int                   `json:"common_output_level"`
	AbsoluteTolerance      float64               `json:"tested_absolute_error_tolerance"`
	EvalKeySetBytes        int                   `json:"exposed_keyset_serialized_bytes"`
	RelinKeyBytes          int                   `json:"relinearization_key_serialized_bytes"`
	DenseToSparse          int                   `json:"dense_to_sparse_key_serialized_bytes"`
	SparseToDense          int                   `json:"sparse_to_dense_key_serialized_bytes"`
	DenseToSparseLevels    [2]int                `json:"dense_to_sparse_key_levels_qp"`
	SparseToDenseLevels    [2]int                `json:"sparse_to_dense_key_levels_qp"`
	KeySuperset            []sparseKeyEvidence   `json:"exposed_galois_keys"`
	NativeStCMasks         [][]int               `json:"native_stc_support"`
	LogicalStCMasks        [][]int               `json:"logical_stc_support_after_first_factor"`
	Configurations         []sparseMode          `json:"evalmod_modes"`
	Grids                  map[string]gridScreen `json:"real_grid_proxy_screens"`
	Shapes                 []sparseShapeEvidence `json:"workloads"`
	ProcessPeakRSS         int64                 `json:"process_peak_rss_bytes"`
	PostSetupHeap          uint64                `json:"post_setup_heap_bytes_after_gc"`
}

func processPeakRSS(t testing.TB) int64 {
	t.Helper()
	var r syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &r); err != nil {
		t.Fatal(err)
	}
	rss := r.Maxrss
	if runtime.GOOS == "linux" {
		rss *= 1024
	}
	if rss > 8<<30 {
		t.Fatalf("sparse campaign exceeded 8 GiB resident limit: %d", rss)
	}
	return rss
}

func pickCut(f *sparseRefresh, shape sparseShape, mode sparseMode, minLevel int) int {
	best := -1
	var bestCost sparseCosts
	for cuts := range allCuts + 1 {
		cost := f.finishCosts(f.cut(shape, cuts), mode)
		if cost.RetainedLevel < minLevel {
			continue
		}
		score := []int{cost.Rotations, cost.MaskBytes, cost.GaloisBytes, -cost.RetainedLevel}
		bestScore := []int{bestCost.Rotations, bestCost.MaskBytes, bestCost.GaloisBytes, -bestCost.RetainedLevel}
		if best == -1 || slices.Compare(score, bestScore) < 0 {
			best, bestCost = cuts, cost
		}
	}
	return best
}

func cutString(cuts int) string {
	return fmt.Sprintf("%03b", cuts)
}

type sparsePreparedInput struct {
	clear  []complex128
	cipher *rlwe.Ciphertext
	prefix *rlwe.Ciphertext
}

func (f *sparseRefresh) campaignInputs(t testing.TB) []sparsePreparedInput {
	t.Helper()
	inputs := make([]sparsePreparedInput, campaignInputCount)
	for i := range inputs {
		x := sparseInput(i)
		ct, err := f.input(x)
		input := must(t, ct, err)
		w, err := f.prefix(input)
		inputs[i] = sparsePreparedInput{x, input, must(t, w, err)}
	}
	return inputs
}

func (f *sparseRefresh) inspectShape(t *testing.T, shape sparseShape, inputs []sparsePreparedInput) sparseShapeEvidence {
	t.Helper()
	s := sparseShapeEvidence{
		ShapeName: shape.name, ProjectionOffsets: offsets(shape.app),
		ChosenCut: cutString(pickCut(f, shape, f.modes[0], 3)),
	}
	clearGain := rowGain(f.cut(shape, 0).segments[0].clear)
	for _, mode := range f.modes {
		reduced := make([]*rlwe.Ciphertext, len(inputs))
		for i, in := range inputs {
			ct, err := f.reduce(in.prefix, mode)
			reduced[i] = must(t, ct, err)
			if mode.Name == f.modes[0].Name {
				stock, err := f.stock.Bootstrap(in.cipher.CopyNew())
				stock = must(t, stock, err)
				s.NativeMaxError = max(s.NativeMaxError, f.checkSparse(t, stock, in.clear, f.residual.MaxLevel()))
				wide, err := f.decode(stock, sparseLogSlots+1, stock.Scale)
				wide = must(t, wide, err)
				s.NativePeriodicity = max(s.NativePeriodicity, maxError(wide[:sparseSlots], wide[sparseSlots:]))
			}
		}
		for cuts := range allCuts + 1 {
			clear := f.cut(shape, cuts)
			p, err := f.prepare(clear, mode)
			p = must(t, p, err)
			r := sparseCutEvidence{Cut: cutString(cuts), Mode: mode.Name, Cost: p.cost}
			for i, in := range inputs {
				intent := clearApply(shape.app, in.clear)
				out, err := f.tail(reduced[i], p, false)
				raw := must(t, out, err)
				r.RawScale = raw.Scale.Float64()
				r.MaxRaw = max(r.MaxRaw, f.checkSparse(t, raw, intent, p.cost.RetainedLevel))
				if cuts == allCuts {
					trace, err := f.calibrate(in.cipher, in.prefix, reduced[i], raw, in.clear, shape, mode)
					trace = must(t, trace, err)
					if trace.TotalError > trace.Triangle+1e-14 {
						t.Fatalf("diagnostic residual terms fail the triangle inequality: %+v", trace)
					}
					gain := mode.eval.Parameters.ScalingFactor().Div(f.residual.DefaultScale()).Float64()
					s.Traces = append(s.Traces, sparseTraceEvidence{mode.Name, i, maxMagnitude(in.clear), gain * clearGain, trace})
				}
				f.stock.DropLevel(raw, raw.Level()-commonOutputLevel)
				r.EqualScale = raw.Scale.Float64()
				r.MaxEqual = max(r.MaxEqual, f.checkSparse(t, raw, intent, commonOutputLevel))
			}
			r.Passes = max(r.MaxEqual, r.MaxRaw) <= sparseCampaignTolerance
			s.Cuts = append(s.Cuts, r)
		}
	}
	processPeakRSS(t)
	return s
}

type sparseTimedPlan struct {
	plan   sparsePlan
	native bool
}

func (f *sparseRefresh) timedTail(in *rlwe.Ciphertext, p sparseTimedPlan, normalize bool) (*rlwe.Ciphertext, error) {
	if !p.native {
		return f.tail(in, p.plan, normalize)
	}
	out, err := f.stock.SlotsToCoeffs(in, nil)
	if err != nil {
		return nil, err
	}
	app := p.plan.stage[len(p.plan.stage)-1]
	if out, err = f.lin.EvaluateNew(out, lintrans.LinearTransformation(app)); err != nil {
		return nil, err
	}
	if err := f.stock.Rescale(out, out); err != nil {
		return nil, err
	}
	if normalize {
		f.stock.DropLevel(out, out.Level()-commonOutputLevel)
	}
	return out, nil
}

func (f *sparseRefresh) timeShape(t *testing.T, reps int, shape sparseShape, inputs []sparsePreparedInput) []sparseTiming {
	t.Helper()
	base := f.modes[0]
	cuts := []int{allCuts, 3, 1, 0}
	if picked := pickCut(f, shape, base, 3); !slices.Contains(cuts, picked) {
		cuts = append(cuts, picked)
	}
	plans := make([]sparseTimedPlan, 0, len(cuts)+len(f.modes))
	for _, mask := range cuts {
		p, err := f.prepare(f.cut(shape, mask), base)
		plans = append(plans, sparseTimedPlan{must(t, p, err), false})
	}
	// Share the same application mask between native and optimized separation.
	plans = append(plans, sparseTimedPlan{plans[0].plan, true})
	for _, mode := range f.modes[1:] {
		p, err := f.prepare(f.cut(shape, allCuts), mode)
		plans = append(plans, sparseTimedPlan{must(t, p, err), false})
	}
	for _, p := range plans {
		reduced, err := f.reduce(inputs[0].prefix, p.plan.mode)
		warm, err := f.timedTail(must(t, reduced, err), p, true)
		f.checkSparse(t, must(t, warm, err), clearApply(shape.app, inputs[0].clear), commonOutputLevel)
	}
	runtime.GC()
	processPeakRSS(t)

	output := make([]sparseTiming, 0, 2*reps*len(plans))
	for rep := range reps {
		inputIndex := rep % len(inputs)
		in := inputs[inputIndex]
		for i := range plans {
			position := (rep + i) % len(plans)
			if rep%2 != 0 {
				position = len(plans) - 1 - position
			}
			p := plans[position]
			for order := range 2 {
				normalize := (rep+i+order)%2 == 0
				scope := "retained"
				level := p.plan.cost.RetainedLevel
				if normalize {
					scope, level = "equal", commonOutputLevel
				}

				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				start := time.Now()
				w, err := f.prefix(in.cipher)
				afterPrefix := time.Now()
				if err != nil {
					t.Fatal(err)
				}
				reduced, err := f.reduce(w, p.plan.mode)
				afterReduction := time.Now()
				if err != nil {
					t.Fatal(err)
				}
				out, err := f.timedTail(reduced, p, normalize)
				end := time.Now()
				runtime.ReadMemStats(&after)
				if err != nil {
					t.Fatal(err)
				}
				error := f.checkSparse(t, out, clearApply(shape.app, in.clear), level)
				label := cutString(p.plan.cut.cuts)
				if p.native {
					label = "native+app"
				}
				output = append(output, sparseTiming{
					Scope: scope, Cut: label, Mode: p.plan.mode.Name,
					Repetition: rep, Position: i*2 + order, Input: inputIndex,
					OutputLevel: level, OutputScale: out.Scale.Float64(),
					Elapsed: end.Sub(start).Nanoseconds(), Prefix: afterPrefix.Sub(start).Nanoseconds(),
					Reduction: afterReduction.Sub(afterPrefix).Nanoseconds(), Suffix: end.Sub(afterReduction).Nanoseconds(),
					Allocated: after.TotalAlloc - before.TotalAlloc, GCs: after.NumGC - before.NumGC, MaxSlotError: error,
				})
				processPeakRSS(t)
			}
		}
	}
	return output
}

// Keep the published-size refresh and interleaved timing opt-in for CPU CI.
func TestSparseRefreshCampaign(t *testing.T) {
	report := os.Getenv("MOLLU_SPARSE_REFRESH_REPORT")
	if report == "" {
		t.Skip("set MOLLU_SPARSE_REFRESH_REPORT to an output JSON path")
	}
	reps, err := strconv.Atoi(os.Getenv("MOLLU_SPARSE_REFRESH_REPS"))
	if err != nil || reps < 0 {
		t.Fatal("set MOLLU_SPARSE_REFRESH_REPS to a nonnegative iteration count")
	}
	threads := runtime.GOMAXPROCS(0)
	if threads > 2 {
		t.Fatal("sparse refresh campaign needs GOMAXPROCS=2 or lower")
	}

	auxBits := []int{56, 56}
	if input := os.Getenv("MOLLU_SPARSE_REFRESH_AUX_BITS"); input != "" {
		auxBits = nil
		for _, value := range strings.Split(input, ",") {
			bits, err := strconv.Atoi(value)
			if err != nil || bits < 1 {
				t.Fatal("set MOLLU_SPARSE_REFRESH_AUX_BITS to comma-separated positive bit sizes")
			}
			auxBits = append(auxBits, bits)
		}
	}
	f, err := newSparseRefresh(15, auxBits)
	f = must(t, f, err)
	t.Logf("sparse profile N=%d Q=%v P=%v", f.params.N(), f.params.Q(), f.params.P())
	shapes := []sparseShape{f.shape(true), f.shape(false)}
	if err := f.extendKeys(shapes); err != nil {
		t.Fatal(err)
	}
	runtime.GC()
	var initialHeap runtime.MemStats
	runtime.ReadMemStats(&initialHeap)
	t.Logf("generated shared keys bytes=%d process peak RSS=%d", f.keys.BinarySize(), processPeakRSS(t))

	ev := sparseEvidence{
		Source:    "Lattigo v6.2.0 N15QP880H16384H32 derivative",
		GoVersion: runtime.Version(), GOOS: runtime.GOOS, GOARCH: runtime.GOARCH, GOMAXPROCS: threads,
		N: f.params.N(), Slots: sparseSlots, WidenedSlots: wideSlots,
		ResidualQ: f.residual.Q(), ResidualP: f.residual.P(),
		BootstrapQ: f.params.Q(), BootstrapP: f.params.P(), BootstrapLogQP: f.params.LogQP(),
		SecretDistribution: fmt.Sprintf("%#v", f.residual.Xs()), ErrorDistribution: fmt.Sprintf("%#v", f.params.Xe()),
		BootstrapDefaultSecret: fmt.Sprintf("%#v", f.params.Xs()),
		EphemeralWeight:        f.stock.EphemeralSecretWeight, Scale: f.residual.DefaultScale().Float64(),
		EvalModScale: f.stock.Mod1Parameters.ScalingFactor().Float64(), EvalModStartingLevel: f.stock.Mod1Parameters.LevelQ,
		EvalModK: f.stock.Mod1Parameters.K, MessageRatio: f.stock.Mod1Parameters.MessageRatio(),
		CommonOutputLevel: commonOutputLevel, AbsoluteTolerance: sparseCampaignTolerance,
		EvalKeySetBytes: f.keys.BinarySize(), RelinKeyBytes: f.keys.RelinearizationKey.BinarySize(),
		DenseToSparse: f.keys.EvkDenseToSparse.BinarySize(), SparseToDense: f.keys.EvkSparseToDense.BinarySize(),
		DenseToSparseLevels: [2]int{f.keys.EvkDenseToSparse.LevelQ(), f.keys.EvkDenseToSparse.LevelP()},
		SparseToDenseLevels: [2]int{f.keys.EvkSparseToDense.LevelQ(), f.keys.EvkSparseToDense.LevelP()},
		Configurations:      f.modes, Grids: make(map[string]gridScreen), PostSetupHeap: initialHeap.HeapAlloc,
	}
	for _, mode := range f.modes {
		ev.Grids[mode.Name] = newClearMod1(mode).gridScreen(mode)
	}
	for _, d := range f.clearStC {
		ev.NativeStCMasks = append(ev.NativeStCMasks, offsets(d))
	}
	for _, d := range f.logicalStC[1:] {
		ev.LogicalStCMasks = append(ev.LogicalStCMasks, offsets(d))
	}
	for id, key := range f.keys.GaloisKeys {
		ev.KeySuperset = append(ev.KeySuperset, sparseKeyEvidence{id, key.LevelQ(), key.LevelP(), key.BinarySize()})
	}
	slices.SortFunc(ev.KeySuperset, func(a, b sparseKeyEvidence) int { return int(a.GaloisID) - int(b.GaloisID) })

	inputs := f.campaignInputs(t)
	for _, shape := range shapes {
		e := f.inspectShape(t, shape, inputs)
		t.Logf("correctness %s cuts=%d, selected=%s, native error=%g", shape.name, len(e.Cuts), e.ChosenCut, e.NativeMaxError)
		if reps > 0 && e.NativeMaxError <= sparseCampaignTolerance && e.NativePeriodicity <= sparseCampaignTolerance {
			e.Timings = f.timeShape(t, reps, shape, inputs)
			t.Logf("timings %s samples=%d process peak RSS=%d", shape.name, len(e.Timings), processPeakRSS(t))
		}
		ev.Shapes = append(ev.Shapes, e)
		runtime.GC()
	}
	ev.ProcessPeakRSS = processPeakRSS(t)
	b, err := json.MarshalIndent(ev, "", "  ")
	if err != nil {
		t.Fatal(err)
	}
	if err := os.WriteFile(report, append(b, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
	t.Logf("wrote %s (peak RSS %.3g GiB)", report, math.Ldexp(float64(ev.ProcessPeakRSS), -30))
	for _, shape := range ev.Shapes {
		if shape.NativeMaxError > sparseCampaignTolerance || shape.NativePeriodicity > sparseCampaignTolerance {
			t.Errorf("%s native bootstrap/layout baseline failed: error %g, mismatch %g", shape.ShapeName, shape.NativeMaxError, shape.NativePeriodicity)
		}
	}
}
