package refresh

import (
	"encoding/json"
	"fmt"
	"math"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/lintrans"
	common "github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring/ringqp"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const asymmetricTolerance = 2e-4

const (
	asymmetricPass                = "within-tolerance"
	asymmetricExpectedFailure     = "expected-precision-failure"
	asymmetricUnexpectedPass      = "unexpected-candidate-pass"
	asymmetricUnexpectedError     = "unexpected-execution-error"
	asymmetricUnexpectedPrecision = "unexpected-precision-failure"
)

type asymmetricStage struct {
	Name      string  `json:"stage"`
	Level     int     `json:"level_q"`
	Scale     float64 `json:"scale"`
	LogCols   int     `json:"log_columns"`
	ElapsedNS int64   `json:"elapsed_ns"`
}

type asymmetricSuffix struct {
	Stages            []asymmetricStage   `json:"stages"`
	ReducedInputKNorm float64             `json:"evalmod_input_k_times_real_infinity_norm"`
	ReducedInputImag  float64             `json:"evalmod_input_imag_infinity_norm"`
	ReducedInputK     float64             `json:"evalmod_k"`
	SlotError         float64             `json:"abs_complex_refresh_error"`
	ApplicationError  float64             `json:"abs_complex_application_error"`
	RefreshErrors     *prefixComplexError `json:"refresh_complex_error_metrics,omitempty"`
	ApplicationErrors *prefixComplexError `json:"application_complex_error_metrics,omitempty"`
	ApplicationImag   float64             `json:"application_imaginary_residual_inf,omitempty"`
	WithinTolerance   bool                `json:"within_application_tolerance"`
	Error             string              `json:"execution_error,omitempty"`
}

type asymmetricRun struct {
	Name                    string            `json:"basis_name"`
	P                       []uint64          `json:"p"`
	LogQP                   float64           `json:"log2_qp"`
	NativeCapViolations     []int             `json:"native_cap_violations_by_q_prefix"`
	GroupedCapViolations    []int             `json:"grouped_cap_violations_by_q_prefix,omitempty"`
	LowCap                  bool              `json:"q0_meets_low_cap"`
	GroupedEnds             []int             `json:"grouped_end_indices,omitempty"`
	LowLevels               [2]int            `json:"dense_to_sparse_qp_levels"`
	ReturnLevels            [2]int            `json:"sparse_to_dense_qp_levels"`
	NativeReturnRows        int               `json:"native_return_rows"`
	GroupedReturnRows       int               `json:"grouped_return_rows,omitempty"`
	NativeReturnBytes       int               `json:"native_return_serialized_bytes"`
	GroupedReturnPayload    int               `json:"grouped_return_raw_payload_bytes,omitempty"`
	NativeExposedBytes      int               `json:"native_full_keyset_serialized_bytes"`
	GaloisKeys              []uint64          `json:"native_galois_elements"`
	KeyGenNS                int64             `json:"native_key_gen_ns"`
	ScaleDown               asymmetricStage   `json:"scale_down"`
	Low                     asymmetricStage   `json:"low_switch"`
	LowPhase                string            `json:"low_switch_phase_error"`
	RaiseScalar             uint64            `json:"raise_scalar"`
	PreAggregationExact     bool              `json:"preaggregation_same_qp_accumulators"`
	NativeAndExactLowerSame bool              `json:"native_and_exact_lower_coefficients_equal"`
	ReturnPhase             string            `json:"native_return_phase_error"`
	GroupedReturnPhase      string            `json:"grouped_return_phase_error,omitempty"`
	TracePhase              string            `json:"native_modup_trace_phase_error"`
	TraceTargetNorm         string            `json:"clear_projected_phase_norm"`
	StockModUp              asymmetricStage   `json:"stock_mod_up"`
	IndependentModUpEqual   bool              `json:"independent_modup_same_ciphertext"`
	Native                  asymmetricSuffix  `json:"native_suffix"`
	NativeAssessment        string            `json:"native_assessment"`
	Hybrid                  *asymmetricSuffix `json:"grouped_return_one56_suffix,omitempty"`
	HybridTracePhase        string            `json:"hybrid_trace_phase_error,omitempty"`
}

func asymmetricKeys(p bootstrapping.Parameters, full *rlwe.SecretKey, fixture asymmetricFixture, app common.LinearTransformation) (*bootstrapping.EvaluationKeys, []uint64) {
	params := p.BootstrappingParameters
	gen := rlwe.NewKeyGenerator(params)
	galois := slices.Concat(p.GaloisElements(params), app.GaloisElements(params))
	slices.Sort(galois)
	galois = slices.Compact(galois)
	return &bootstrapping.EvaluationKeys{
		EvkDenseToSparse:    fixture.lowKey,
		EvkSparseToDense:    gen.GenEvaluationKeyNew(fixture.sparse, full),
		MemEvaluationKeySet: rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(full), gen.GenGaloisKeysNew(galois, full)...),
	}, galois
}

func asymmetricStep(name string, ct *rlwe.Ciphertext, start time.Time) asymmetricStage {
	return asymmetricStage{Name: name, Level: ct.Level(), Scale: ct.Scale.Float64(), LogCols: ct.LogDimensions.Cols, ElapsedNS: time.Since(start).Nanoseconds()}
}

func decodeAsymmetric(p ckks.Parameters, key *rlwe.SecretKey, ct *rlwe.Ciphertext, logSlots int, scale rlwe.Scale) ([]complex128, error) {
	pt := rlwe.NewDecryptor(p, key).DecryptNew(ct)
	pt.LogDimensions.Cols = logSlots
	pt.Scale = scale
	out := make([]complex128, 1<<logSlots)
	return out, ckks.NewEncoder(p).Decode(pt, out)
}

func asymmetricFinite(v float64) bool {
	return !math.IsNaN(v) && !math.IsInf(v, 0)
}

func runAsymmetricSuffix(p ckks.Parameters, eval *bootstrapping.Evaluator, key *rlwe.SecretKey, raised *rlwe.Ciphertext, logSlots int, app common.LinearTransformation, x, want []complex128) (out asymmetricSuffix, applied *rlwe.Ciphertext) {
	stage := "coeffs_to_slots"
	defer func() {
		if r := recover(); r != nil {
			out.Error = fmt.Sprintf("%s panic: %v", stage, r)
			applied = nil
		}
	}()
	fmtErr := func(err error) asymmetricSuffix {
		out.Error = fmt.Sprintf("%s: %v", stage, err)
		return out
	}
	recordStage := func(ct *rlwe.Ciphertext, start time.Time) error {
		entry := asymmetricStep(stage, ct, start)
		if !asymmetricFinite(entry.Scale) || entry.Scale <= 0 {
			return fmt.Errorf("invalid stage scale %g", entry.Scale)
		}
		out.Stages = append(out.Stages, entry)
		return nil
	}
	start := time.Now()
	re, im, err := eval.CoeffsToSlots(raised)
	if err != nil {
		return fmtErr(err), nil
	}
	if err := recordStage(re, start); err != nil {
		return fmtErr(err), nil
	}
	if im != nil {
		return fmtErr(fmt.Errorf("expected repacked sparse ciphertext, got distinct imaginary component")), nil
	}
	if !asymmetricFinite(eval.Mod1Parameters.K) || eval.Mod1Parameters.K <= 0 {
		return fmtErr(fmt.Errorf("invalid EvalMod interval")), nil
	}
	out.ReducedInputK = eval.Mod1Parameters.K
	packed, err := decodeAsymmetric(p, key, re, logSlots+1, eval.Mod1Parameters.ScalingFactor())
	if err != nil {
		return fmtErr(err), nil
	}
	for _, z := range packed {
		re := math.Abs(real(z)) * out.ReducedInputK
		im := math.Abs(imag(z))
		if !asymmetricFinite(re) || !asymmetricFinite(im) {
			return fmtErr(fmt.Errorf("nonfinite decoded EvalMod input")), nil
		}
		out.ReducedInputKNorm = max(out.ReducedInputKNorm, re)
		out.ReducedInputImag = max(out.ReducedInputImag, im)
	}
	stage = "eval_mod"
	start = time.Now()
	re, err = eval.EvalMod(re)
	if err != nil {
		return fmtErr(err), nil
	}
	if err := recordStage(re, start); err != nil {
		return fmtErr(err), nil
	}
	stage = "slots_to_coeffs"
	start = time.Now()
	ct, err := eval.SlotsToCoeffs(re, nil)
	if err != nil {
		return fmtErr(err), nil
	}
	if err := recordStage(ct, start); err != nil {
		return fmtErr(err), nil
	}
	clear, err := decodeAsymmetric(p, key, ct, logSlots, ct.Scale)
	if err != nil {
		return fmtErr(err), nil
	}
	refreshErrors, err := prefixSlotErrors(clear, x, math.MaxFloat64)
	if err != nil {
		return fmtErr(err), nil
	}
	out.SlotError, out.RefreshErrors = refreshErrors.Max, refreshErrors
	stage = "application"
	start = time.Now()
	ct, err = lintrans.NewEvaluator(eval.Evaluator).EvaluateNew(ct, lintrans.LinearTransformation(app))
	if err != nil {
		return fmtErr(err), nil
	}
	if err = eval.Rescale(ct, ct); err != nil {
		return fmtErr(err), nil
	}
	if err := recordStage(ct, start); err != nil {
		return fmtErr(err), nil
	}
	if ct.Level() != 2 || ct.LogSlots() != logSlots || ct.Degree() != 1 ||
		!ct.IsNTT || ct.IsMontgomery || math.Abs(math.Log2(ct.Scale.Float64())-31) > 1e-9 {
		return fmtErr(fmt.Errorf("unexpected output level %d, scale %g", ct.Level(), ct.Scale.Float64())), nil
	}
	clear, err = decodeAsymmetric(p, key, ct, logSlots, ct.Scale)
	if err != nil {
		return fmtErr(err), nil
	}
	applicationErrors, err := prefixSlotErrors(clear, want, math.MaxFloat64)
	if err != nil {
		return fmtErr(err), nil
	}
	out.ApplicationError, out.ApplicationErrors = applicationErrors.Max, applicationErrors
	for i, value := range clear {
		out.ApplicationImag = max(out.ApplicationImag, math.Abs(imag(value-want[i])))
	}
	out.WithinTolerance = out.ApplicationError <= asymmetricTolerance
	return out, ct
}

type asymmetricHybridInput struct {
	stats  *asymmetricRun
	ct     *rlwe.Ciphertext
	target asymmetricLift
}

func probeAsymmetricBridge(t *testing.T, p ckks.Parameters, fixture asymmetricFixture, dense, sparse *rlwe.SecretKey, eval *bootstrapping.Evaluator, in *rlwe.Ciphertext, stats *asymmetricRun) (*rlwe.Ciphertext, asymmetricLift) {
	t.Helper()
	start := time.Now()
	scaled, _, err := eval.ScaleDown(in.CopyNew())
	scaled = must(t, scaled, err)
	stats.ScaleDown = asymmetricStep("scale_down", scaled, start)
	low := scaled.CopyNew()
	start = time.Now()
	if err := eval.ApplyEvaluationKey(low, fixture.lowKey, low); err != nil {
		t.Fatal(err)
	}
	stats.Low = asymmetricStep("dense_to_sparse", low, start)
	wantedLow := rlwe.NewDecryptor(p, dense).DecryptNew(scaled).Value
	p.RingQ().AtLevel(0).INTT(wantedLow, wantedLow)
	stats.LowPhase = asymmetricPhaseError(p, low, fixture.sparse, wantedLow)
	lift := liftAsymmetric(p, low, sparse, eval.Mod1Parameters.ScalingFactor().Float64()/eval.Mod1Parameters.MessageRatio())
	stats.RaiseScalar = lift.scalar
	key := &eval.EvkSparseToDense.GadgetCiphertext
	digits := make([]ringqp.Poly, len(key.Value))
	rows := make([]rlwe.VectorQP, len(key.Value))
	for i := range digits {
		digits[i], rows[i] = lift.digit, key.Value[i][0]
	}
	ks := eval.Evaluator.Evaluator
	native := asymmetricAcc(p, low.MetaData)
	if err := ks.GadgetProductHoistedLazy(p.MaxLevel(), digits, key, native); err != nil {
		t.Fatal(err)
	}
	r := p.RingQP()
	aggregate := asymmetricMultiply(p, low.MetaData, asymmetricAggregate(r, rows), lift.digit)
	stats.PreAggregationExact = r.Equal(native.Value[0], aggregate.Value[0]) && r.Equal(native.Value[1], aggregate.Value[1])
	exact := asymmetricFinishLift(p, ks, aggregate, lift, true)
	returned := asymmetricFinishLift(p, ks, native, lift, false)
	stats.NativeAndExactLowerSame = returned.Equal(exact)
	stats.ReturnPhase = asymmetricPhaseError(p, returned, dense, lift.target)
	lg := eval.CoeffsToSlotsParameters.LogSlots
	gap := 1 << (p.LogN() - lg - 1)
	target := asymmetricTraceTarget(p.RingQ(), lift.target, gap)
	stats.TraceTargetNorm = asymmetricCoefficientNorm(p.RingQ(), target)
	if err := eval.Trace(returned, lg, returned); err != nil {
		t.Fatal(err)
	}
	start = time.Now()
	up, err := eval.ModUp(scaled.CopyNew())
	up = must(t, up, err)
	stats.StockModUp = asymmetricStep("stock_mod_up", up, start)
	stats.IndependentModUpEqual = up.Equal(returned)
	stats.TracePhase = asymmetricPhaseError(p, up, dense, target)
	return up, lift
}

func asymmetricInput(t *testing.T, params ckks.Parameters, f asymmetricFixture, logSlots int) ([]complex128, *rlwe.Ciphertext) {
	t.Helper()
	n := 1 << logSlots
	x := make([]complex128, n)
	for i := range x {
		x[i] = cmplx.Rect(0.30+0.12*math.Cos(float64(3*i)*2*math.Pi/float64(n)), float64(i)*2*math.Pi/float64(n))
	}
	pt := ckks.NewPlaintext(params, 0)
	pt.LogDimensions.Cols = logSlots
	if err := ckks.NewEncoder(params).Encode(x, pt); err != nil {
		t.Fatal(err)
	}
	ct, err := rlwe.NewEncryptor(params, f.main).EncryptNew(pt)
	return x, must(t, ct, err)
}

func runAsymmetricRefresh(t *testing.T, logN, logSlots int) []asymmetricRun {
	t.Helper()
	baseline := asymmetricParameters(t, logN, logSlots, asymmetricBases[0].p)
	f := newAsymmetricFixture(t, baseline.ResidualParameters)
	n := 1 << logSlots
	x, ct := asymmetricInput(t, f.residual, f, logSlots)
	a := projection(n, []int{0, n / 2}, f.residual.EncodingPrecision())
	want := clearApply(a, x)
	measurements := make([]asymmetricRun, len(asymmetricBases))
	var hybrids []asymmetricHybridInput
	// Evaluate the one-56 reference last and reuse its public suffix keys with
	// the same dense secret. Hybrids retain only Q ciphertexts between profiles.
	for k := range asymmetricBases {
		i := (k + 1) % len(asymmetricBases)
		basis, stats := asymmetricBases[i], &measurements[i]
		t.Logf("start %s N=%d slots=%d", basis.name, 1<<logN, n)
		asymmetricValidate(t, logN, basis.p)
		bp := asymmetricParameters(t, logN, logSlots, basis.p)
		p := bp.BootstrappingParameters
		*stats = asymmetricRun{Name: basis.name, P: basis.p, LogQP: p.LogQP(), NativeCapViolations: asymmetricCapCounts(p.Parameters, nil),
			LowCap: p.Q()[0] <= basis.p[0]/4, LowLevels: [2]int{f.lowKey.LevelQ(), f.lowKey.LevelP()}}
		if len(basis.p) == 2 {
			stats.GroupedEnds = groupEnds(t, p.Parameters, "greedy")
			stats.GroupedCapViolations = asymmetricCapCounts(p.Parameters, stats.GroupedEnds)
		}
		app, err := encodeTransform(p, a, 3, p.MaxLevelP(), logSlots, rlwe.NewScale(p.Q()[3]))
		app = must(t, app, err)
		dense, sparse := asymmetricExtend(p, f.main), asymmetricExtend(p, f.sparse)
		start := time.Now()
		keys, gal := asymmetricKeys(bp, dense, f, app)
		stats.KeyGenNS = time.Since(start).Nanoseconds()
		stats.GaloisKeys, stats.NativeExposedBytes = gal, keys.BinarySize()
		ret := keys.EvkSparseToDense
		stats.ReturnLevels, stats.NativeReturnRows, stats.NativeReturnBytes = [2]int{ret.LevelQ(), ret.LevelP()}, len(ret.Value), ret.BinarySize()
		eval, err := bootstrapping.NewEvaluator(bp, keys)
		eval = must(t, eval, err)
		up, lift := probeAsymmetricBridge(t, p, f, dense, sparse, eval, ct, stats)
		stats.Native, _ = runAsymmetricSuffix(p, eval, dense, up, logSlots, app, x, want)
		stats.NativeAssessment = assessAsymmetricSuffix(stats.Native, len(basis.p) > 1)
		t.Logf("%s %s low=%s return=%s trace=%s DFT input |K Re|=%g abs error=%g failure=%s",
			basis.name, stats.NativeAssessment, stats.LowPhase, stats.ReturnPhase, stats.TracePhase,
			stats.Native.ReducedInputKNorm, stats.Native.ApplicationError, stats.Native.Error)
		if len(basis.p) == 2 {
			groups := intervalGroups(t, stats.GroupedEnds)
			bank := makeIndexedPrefixBank(t, p.Parameters, sparse, dense, groups)
			rows := make([]rlwe.VectorQP, len(groups))
			for j, group := range groups {
				row := bank.rows[group]
				rows[j] = row.row[:]
			}
			stats.GroupedReturnRows = len(rows)
			stats.GroupedReturnPayload = 16 * p.N() * (p.QCount() + p.PCount()) * len(rows)
			acc := asymmetricMultiply(p, up.MetaData, asymmetricAggregate(p.RingQP(), rows), lift.digit)
			grouped := asymmetricFinishLift(p, eval.Evaluator.Evaluator, acc, lift, true)
			stats.GroupedReturnPhase = asymmetricPhaseError(p, grouped, dense, lift.target)
			hybrids = append(hybrids, asymmetricHybridInput{stats, grouped, asymmetricLift{target: lift.target}})
		} else {
			for _, h := range hybrids {
				if err := eval.Trace(h.ct, logSlots, h.ct); err != nil {
					t.Fatal(err)
				}
				h.stats.HybridTracePhase = asymmetricPhaseError(p, h.ct, dense,
					asymmetricTraceTarget(p.RingQ(), h.target.target, 1<<(logN-logSlots-1)))
				result, _ := runAsymmetricSuffix(p, eval, dense, h.ct, logSlots, app, x, want)
				h.stats.Hybrid = &result
				t.Logf("hybrid %s grouped return=%s trace=%s app error=%g failure=%s", h.stats.Name, h.stats.GroupedReturnPhase,
					h.stats.HybridTracePhase, result.ApplicationError, result.Error)
			}
		}
		processPeakRSS(t)
		runtime.GC()
	}
	return measurements
}

func assessAsymmetricSuffix(result asymmetricSuffix, expectPrecisionFailure bool) string {
	switch {
	case result.Error != "" || len(result.Stages) != 4:
		return asymmetricUnexpectedError
	case expectPrecisionFailure && result.WithinTolerance:
		return asymmetricUnexpectedPass
	case expectPrecisionFailure:
		return asymmetricExpectedFailure
	case result.WithinTolerance:
		return asymmetricPass
	default:
		return asymmetricUnexpectedPrecision
	}
}

func checkAsymmetricRefresh(t *testing.T, rows []asymmetricRun) {
	t.Helper()
	for _, row := range rows {
		if !row.PreAggregationExact || !row.NativeAndExactLowerSame || !row.IndependentModUpEqual {
			t.Errorf("%s reference mismatch: accumulator=%t lowering=%t ModUp=%t",
				row.Name, row.PreAggregationExact, row.NativeAndExactLowerSame, row.IndependentModUpEqual)
		}
		if len(row.P) == 1 {
			if row.NativeAssessment != asymmetricPass {
				t.Errorf("%s %s: stage error=%q application error=%g", row.Name, row.NativeAssessment,
					row.Native.Error, row.Native.ApplicationError)
			}
			continue
		}
		if row.NativeAssessment != asymmetricExpectedFailure {
			t.Errorf("%s %s: stage error=%q application error=%g", row.Name, row.NativeAssessment,
				row.Native.Error, row.Native.ApplicationError)
		}
		if row.Hybrid == nil {
			t.Errorf("%s hybrid missing", row.Name)
		} else if status := assessAsymmetricSuffix(*row.Hybrid, false); status != asymmetricPass {
			t.Errorf("%s hybrid %s: stage error=%q application error=%g", row.Name, status, row.Hybrid.Error, row.Hybrid.ApplicationError)
		}
	}
}

func TestAsymmetricRefreshSmall(t *testing.T) {
	for _, basis := range asymmetricBases {
		asymmetricValidate(t, 15, basis.p)
	}
	q := groupedSwitchQ[0]
	if got := asymmetricCentered(q/2, q, false); got != int64(q/2) {
		t.Fatal("unexpected odd lower midpoint for mask")
	}
	if got := asymmetricCentered(q/2, q, true); got != -int64(q/2+1) {
		t.Fatal("unexpected odd lower midpoint for body")
	}
	checkAsymmetricRefresh(t, runAsymmetricRefresh(t, 8, 5))
}

func TestAsymmetricRefreshReference(t *testing.T) {
	path := os.Getenv("MOLLU_ASYMMETRIC_REFRESH_REPORT")
	if path == "" {
		t.Skip("set MOLLU_ASYMMETRIC_REFRESH_REPORT to run the CPU experiment")
	}
	if runtime.GOMAXPROCS(0) > 2 {
		t.Fatal("run with GOMAXPROCS=2")
	}
	rows := runAsymmetricRefresh(t, 15, 7)
	record := struct {
		GoVersion       string          `json:"go_version"`
		GOOS            string          `json:"goos"`
		GOArch          string          `json:"goarch"`
		Q               []uint64        `json:"q"`
		N               int             `json:"ring_degree"`
		Slots           int             `json:"complex_slots"`
		Tolerance       float64         `json:"application_tolerance"`
		SecretWeight    int             `json:"dense_weight"`
		EphemeralWeight int             `json:"sparse_weight"`
		PeakRSS         int64           `json:"peak_rss_bytes"`
		Profiles        []asymmetricRun `json:"profiles"`
	}{runtime.Version(), runtime.GOOS, runtime.GOARCH, groupedSwitchQ, 32768, 128, asymmetricTolerance,
		16384, 32, processPeakRSS(t), rows}
	data, err := json.MarshalIndent(record, "", "  ")
	data = must(t, data, err)
	if err := os.WriteFile(path, append(data, '\n'), 0o644); err != nil {
		t.Fatal(err)
	}
	checkAsymmetricRefresh(t, rows)
}
