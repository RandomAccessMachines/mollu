package quantized

import (
	"encoding/json"
	"fmt"
	"maps"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const rmsRefreshQ0 = uint64(87961108481)
const rmsRefreshP0 = uint64(4503599627763713)
const rmsRefreshRatio = 8
const rmsRefreshLogScale = 40
const rmsRefreshK = 18
const rmsRefreshDegree = 48
const rmsRefreshOutput = 6
const rmsRefreshKeyLimit = 8 << 30

var rmsRefreshResidual = []uint64{rmsRefreshQ0, 17179672577, 17180262401, 17179410433, 17180393473, 17181442049, 17173774337}

type rmsRefreshProfile struct {
	Angles  int `json:"double_angles"`
	Inverse int `json:"inverse_degree"`
}

type rmsRefreshKeyCap struct {
	Cap       int      `json:"q_level"`
	Consumers []string `json:"consumers"`
}

func rmsRefreshParameters(logN, logSlots int, profile rmsRefreshProfile) (bootstrapping.Parameters, error) {
	residual, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, RingType: ring.Standard, Q: rmsRefreshResidual, P: []uint64{rmsRefreshP0}, LogDefaultScale: 34,
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	config, err := bootstrapping.NewParametersFromLiteral(residual, bootstrapping.ParametersLiteral{
		LogN: utils.Pointy(logN), LogSlots: utils.Pointy(logSlots), LogP: []int{52},
		Xs: residual.Xs(), Xe: residual.Xe(),
		CoeffsToSlotsFactorizationDepthAndLogScales: [][]int{{42}, {42}, {42}},
		SlotsToCoeffsFactorizationDepthAndLogScales: [][]int{{36}, {36}, {36}},
		EvalModLogScale: utils.Pointy(rmsRefreshLogScale), K: utils.Pointy(rmsRefreshK),
		Mod1Degree: utils.Pointy(rmsRefreshDegree), DoubleAngle: utils.Pointy(profile.Angles),
		Mod1InvDegree: utils.Pointy(profile.Inverse), EphemeralSecretWeight: utils.Pointy(32),
		LogMessageRatio: utils.Pointy(3), Mod1Type: mod1.CosDiscrete,
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	// Keep the exact B171 P0. The stock literal generates P by size.
	config.BootstrappingParameters, err = ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, RingType: ring.Standard, Q: config.BootstrappingParameters.Q(), P: []uint64{rmsRefreshP0},
		LogDefaultScale: 34, Xs: residual.Xs(), Xe: residual.Xe(),
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	config.CoeffsToSlotsParameters.Scaling = new(big.Float).SetFloat64(2)
	config.SlotsToCoeffsParameters.Scaling = new(big.Float).SetFloat64(0.5)
	return config, nil
}

func rmsRefreshCaps(config bootstrapping.Parameters) map[uint64]rmsRefreshKeyCap {
	p := config.BootstrappingParameters
	caps := make(map[uint64]rmsRefreshKeyCap)
	consume := func(ids []uint64, label string, cap int) {
		for _, id := range ids {
			if id == 1 {
				continue
			}
			row := caps[id]
			row.Cap = max(row.Cap, cap)
			row.Consumers = append(row.Consumers, label)
			caps[id] = row
		}
	}
	consume(config.CoeffsToSlotsParameters.GaloisElements(p), "cts", config.CoeffsToSlotsParameters.LevelQ)
	consume(config.SlotsToCoeffsParameters.GaloisElements(p), "stc", config.SlotsToCoeffsParameters.LevelQ)
	consume([]uint64{p.GaloisElementForComplexConjugation()}, "cts_real_imag", config.Mod1ParametersLiteral.LevelQ)
	for i := config.CoeffsToSlotsParameters.LogSlots; i < p.LogMaxSlots(); i++ {
		consume([]uint64{p.GaloisElement(1 << i)}, "raise_trace", p.MaxLevel())
	}
	return caps
}

func rmsRefreshKeyBytes(n, level int) int64 {
	return int64(16 * n * (level + 1) * (level + 2))
}

func rmsRefreshPrice(config bootstrapping.Parameters, caps map[uint64]rmsRefreshKeyCap) map[string]any {
	p := config.BootstrappingParameters
	relin := config.Mod1ParametersLiteral.LevelQ
	capTable := map[int]int{}
	bytes := rmsRefreshKeyBytes(p.N(), relin) + rmsRefreshKeyBytes(p.N(), 0) + rmsRefreshKeyBytes(p.N(), p.MaxLevel())
	for _, cap := range caps {
		bytes += rmsRefreshKeyBytes(p.N(), cap.Cap)
		capTable[cap.Cap]++
	}
	qp := big.NewInt(1)
	var bits float64
	for _, q := range append(p.Q(), p.P()...) {
		qp.Mul(qp, new(big.Int).SetUint64(q))
		bits += math.Log2(float64(q))
	}
	return map[string]any{
		"q": p.Q(), "p": p.P(), "log_n": p.LogN(), "log_slots": config.CoeffsToSlotsParameters.LogSlots,
		"qp_product": qp.String(), "log2_qp": bits, "galois_caps": caps, "galois_cap_counts": capTable,
		"dense_to_sparse_q_cap": 0, "sparse_to_dense_q_cap": p.MaxLevel(), "relin_q_cap": relin,
		"coefficient_key_bytes": bytes, "stock_top_cap_coefficient_bytes": rmsRefreshKeyBytes(p.N(), 0) +
			int64(len(caps)+2)*rmsRefreshKeyBytes(p.N(), p.MaxLevel()),
		"cts_q_level": config.CoeffsToSlotsParameters.LevelQ, "mod1_q_level": config.Mod1ParametersLiteral.LevelQ,
		"stc_q_level": config.SlotsToCoeffsParameters.LevelQ, "output_q_level": rmsRefreshOutput,
	}
}

func rmsRefreshVectors(rows []successorRow, slots int) (fit, model []complex128) {
	fit, model = make([]complex128, slots), make([]complex128, slots)
	for i := range fit {
		h, f := i/terminalAttentionLanes%oddGapHeads, (i/projectionStride)%complexPanelWidth
		if h == 0 {
			row := rows[(i%terminalAttentionLanes)%len(rows)]
			fit[i], model[i] = successorPack(row.Fit, f), successorPack(row.Model, f)
		}
	}
	return
}

func rmsRefreshCoefficients(poly bignum.Polynomial) (float []float64, exact []string) {
	float, exact = make([]float64, len(poly.Coeffs)), make([]string, len(poly.Coeffs))
	for i, c := range poly.Coeffs {
		exact[i] = "0"
		if c != nil {
			q, _ := c[0].Rat(nil)
			exact[i] = q.RatString()
			float[i], _ = c[0].Float64()
		}
	}
	return
}

func rmsRefreshPolyValue(x float64, m mod1.Parameters, cos, inv []float64) float64 {
	// CtS supplies x/K. The pinned evaluator adds -1/(4K).
	x = weightedProjectionCheb(cos, (x-0.25)/m.K)
	alpha := m.Sqrt2Pi
	for i := 0; i < m.DoubleAngle; i++ {
		alpha *= alpha
		x = 2*x*x - alpha
	}
	var y float64
	for i := len(inv) - 1; i >= 0; i-- {
		y = y*x + inv[i]
	}
	return y
}

func rmsRefreshClearPhase(p ckks.Parameters, values []complex128) ([]float64, error) {
	pt := ckks.NewPlaintext(p, 0)
	if err := ckks.NewEncoder(p).Encode(values, pt); err != nil {
		return nil, err
	}
	r := p.RingQ().AtLevel(0)
	ints := r.NewPoly()
	r.INTT(pt.Value, ints)
	phase := make([]float64, p.N())
	for i, v := range ints.Coeffs[0] {
		c := int64(v)
		if v > rmsRefreshQ0/2 {
			c -= int64(rmsRefreshQ0)
		}
		phase[i] = float64(c) / float64(rmsRefreshQ0)
	}
	return phase, nil
}

func rmsRefreshScreen(config bootstrapping.Parameters, m mod1.Parameters, fixture successorFixture) (map[string]any, bool, error) {
	cos, exactCos := rmsRefreshCoefficients(m.Mod1Poly)
	inv, exactInv := rmsRefreshCoefficients(*m.Mod1InvPoly)
	receipts := map[string]any{}
	pass := true
	for _, cohort := range []struct {
		name string
		rows []successorRow
	}{{"warmup", []successorRow{fixture.Warmup}}, {"packet", fixture.Pairs}} {
		fit, _ := rmsRefreshVectors(cohort.rows, config.ResidualParameters.MaxSlots())
		coefficients, err := rmsRefreshClearPhase(config.ResidualParameters, fit)
		if err != nil {
			return nil, false, err
		}
		var radius, total, peak, uncorrected float64
		for _, phase := range coefficients {
			radius = max(radius, math.Abs(phase))
			want := m.QDiff * phase
			var local float64
			for carry := -17; carry <= 17; carry++ {
				y := rmsRefreshPolyValue(float64(carry)+phase, m, cos, inv)
				if !storiesFinite(y) {
					return nil, false, fmt.Errorf("nonfinite scalar profile at carry %d", carry)
				}
				local = max(local, math.Abs(y-want))
				if carry == 1 {
					bad := rmsRefreshPolyValue((float64(carry)+phase)/2, m, cos, inv)
					uncorrected = max(uncorrected, math.Abs(rmsRefreshRatio*bad-rmsRefreshRatio/2*want))
				}
			}
			total += local
			peak = max(peak, local)
		}
		bound := total * rmsRefreshRatio / 2
		receipts[cohort.name] = map[string]any{"physical_coefficient_count": len(coefficients), "principal_radius": radius,
			"max_scalar_polynomial_error": peak, "summed_slot_error_estimate": bound,
			"uncorrected_odd_carry_single_coefficient_error": uncorrected}
		pass = pass && bound <= 5e-4 && radius <= 1.0/rmsRefreshRatio
	}
	return map[string]any{"qdiff": m.QDiff, "sqrt_2pi": m.Sqrt2Pi, "cos_exact_dyadic": exactCos, "inv_exact_dyadic": exactInv,
		"cohorts": receipts, "passes_selection": pass}, pass, nil
}

func rmsRefreshIssue(config bootstrapping.Parameters, dense *rlwe.SecretKey, caps map[uint64]rmsRefreshKeyCap) (*bootstrapping.EvaluationKeys, error) {
	p := config.BootstrappingParameters
	low, err := rlwe.NewParametersFromLiteral(rlwe.ParametersLiteral{
		LogN: p.LogN(), Q: p.Q()[:1], P: p.P()[:1],
	})
	if err != nil {
		return nil, err
	}
	genLow, gen := rlwe.NewKeyGenerator(low), rlwe.NewKeyGenerator(p)
	sparse := genLow.GenSecretKeyWithHammingWeightNew(config.EphemeralSecretWeight)
	d2s := genLow.GenEvaluationKeyNew(dense, sparse)
	s2d := gen.GenEvaluationKeyNew(sparse, dense)
	relinCap := config.Mod1ParametersLiteral.LevelQ
	relin := gen.GenRelinearizationKeyNew(dense, rlwe.EvaluationKeyParameters{LevelQ: &relinCap})
	var ids []uint64
	for g := range caps {
		ids = append(ids, g)
	}
	sort.Slice(ids, func(i, j int) bool { return ids[i] < ids[j] })
	keys := make([]*rlwe.GaloisKey, 0, len(ids))
	for _, g := range ids {
		l := caps[g].Cap
		keys = append(keys, gen.GenGaloisKeyNew(g, dense, rlwe.EvaluationKeyParameters{LevelQ: &l}))
	}
	out := &bootstrapping.EvaluationKeys{EvkDenseToSparse: d2s, EvkSparseToDense: s2d,
		MemEvaluationKeySet: rlwe.NewMemEvaluationKeySet(relin, keys...)}
	for _, g := range config.GaloisElements(p) {
		if _, err := out.GetGaloisKey(g); err != nil {
			return nil, fmt.Errorf("bootstrap key closure for %d: %w", g, err)
		}
	}
	return out, nil
}

func rmsRefreshCheckMatrix(matrix dft.Matrix, p ckks.Parameters, keys *bootstrapping.EvaluationKeys) (int64, error) {
	var bytes int64
	i := 0
	for depth, count := range matrix.Levels {
		for range count {
			f := matrix.Matrices[i]
			i++
			for _, g := range f.GaloisElements(p) {
				if g == 1 {
					continue
				}
				k, err := keys.GetGaloisKey(g)
				if err != nil || k.LevelQ() < matrix.LevelQ-depth || k.LevelP() != 0 {
					return 0, fmt.Errorf("insufficient or absent DFT key %d at Q%d", g, matrix.LevelQ-depth)
				}
			}
			bytes += int64(8 * p.N() * (f.LevelQ + f.LevelP + 2) * len(f.Vec))
		}
	}
	return bytes, nil
}

type rmsRefreshStage struct {
	Level int     `json:"level"`
	Scale float64 `json:"log2_scale"`
	CPU   int64   `json:"diagnostic_process_cpu_ns"`
}

type rmsRefreshPacket struct {
	Stages       map[string]rmsRefreshStage `json:"stages"`
	MaxInteger   float64                    `json:"normalized_cts_max_integer_part"`
	OddCarries   int                        `json:"normalized_cts_odd_carry_count"`
	Radius       float64                    `json:"normalized_cts_max_principal_radius"`
	CtSImag      float64                    `json:"normalized_cts_max_imaginary"`
	MaxEvalMod   float64                    `json:"eval_mod_max_complex_error_to_exported_polynomial"`
	InputNoise   float64                    `json:"max_input_complex_error"`
	RefreshError float64                    `json:"max_added_complex_error"`
	ModelError   float64                    `json:"max_occupied_model_component_error"`
	Guard        float64                    `json:"max_guard_magnitude"`
	DepthError   float64                    `json:"six_level_continuation_max_complex_error"`
	CPU, Wall    int64
	InputStable  bool                  `json:"input_unchanged"`
	StockFailure string                `json:"ratio_256_scale_down_failure"`
	Input        terminalAttentionWire `json:"input"`
	Output       terminalAttentionWire `json:"output"`
	Failure      string                `json:"failure,omitempty"`
	Pass         bool                  `json:"pass"`
}

func rmsRefreshPacketRun(t *testing.T, eval *bootstrapping.Evaluator, dense *rlwe.SecretKey, rows []successorRow) rmsRefreshPacket {
	t.Helper()
	r := rmsRefreshPacket{Stages: make(map[string]rmsRefreshStage)}
	res, p := eval.ResidualParameters, eval.BootstrappingParameters
	m := eval.Mod1Parameters
	fit, model := rmsRefreshVectors(rows, p.MaxSlots())
	enc, encr, dec := ckks.NewEncoder(p), rlwe.NewEncryptor(p, dense), rlwe.NewDecryptor(p, dense)
	makeCT := func(v any, level int, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(res, level)
		pt.Scale = scale
		checkSignedCKKSError(t, enc.Encode(v, pt))
		c, err := encr.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return c
	}
	decode := func(c *rlwe.Ciphertext) ([]complex128, error) {
		v := make([]complex128, p.MaxSlots())
		err := enc.Decode(dec.DecryptNew(c), v)
		return v, err
	}
	observe := func(label string, start int64, ct *rlwe.Ciphertext) {
		r.Stages[label] = rmsRefreshStage{ct.Level(), ct.Scale.Log2(), mvbCPU(t) - start}
	}
	input := makeCT(fit, 0, res.DefaultScale())
	r.Input = terminalAttentionWireRecord(t, "rms_q0", input)
	failure := func(stage string, err error) rmsRefreshPacket {
		r.Failure = fmt.Sprintf("%s: %v", stage, err)
		return r
	}
	control := *eval
	control.Mod1Parameters.LogMessageRatio = 8
	if _, _, err := control.ScaleDown(input.CopyNew()); err != nil {
		r.StockFailure = err.Error()
	} else {
		return failure("ratio 256 control", fmt.Errorf("unexpected ScaleDown success"))
	}
	onlineCPU, startWall := mvbCPU(t), time.Now()
	working := input.CopyNew()
	observe("copy", onlineCPU, working)
	start := mvbCPU(t)
	scaled, _, err := eval.ScaleDown(working)
	if err != nil {
		return failure("scale_down", err)
	}
	if !scaled.Scale.Equal(res.DefaultScale()) || scaled.Level() != 0 {
		return failure("scale_down", fmt.Errorf("expected multiplier one at Q0"))
	}
	observe("scale_down", start, scaled)
	start = mvbCPU(t)
	raised, err := eval.ModUp(scaled)
	if err != nil {
		return failure("mod_up", err)
	}
	if !raised.Scale.Equal(rlwe.NewScale(uint64(1<<(rmsRefreshLogScale-3)))) || raised.Level() != p.MaxLevel() {
		return failure("mod_up", fmt.Errorf("expected exact raise tag and full Q"))
	}
	observe("mod_up", start, raised)
	start = mvbCPU(t)
	realCT, imagCT, err := eval.CoeffsToSlots(raised)
	if err != nil {
		return failure("cts", err)
	}
	if imagCT == nil || realCT.Level() != m.LevelQ || imagCT.Level() != m.LevelQ {
		return failure("cts", fmt.Errorf("missing full-ring channel or incorrect level"))
	}
	observe("cts", start, realCT)
	start = mvbCPU(t)
	re, err := eval.EvalMod(realCT)
	if err != nil {
		return failure("evalmod_real", err)
	}
	im, err := eval.EvalMod(imagCT)
	if err != nil {
		return failure("evalmod_imag", err)
	}
	observe("evalmod", start, re)
	start = mvbCPU(t)
	out, err := eval.SlotsToCoeffs(re, im)
	if err != nil {
		return failure("stc", err)
	}
	observe("stc", start, out)
	r.CPU, r.Wall = mvbCPU(t)-onlineCPU, time.Since(startWall).Nanoseconds()
	if err := projectionIngressMeta(p, out, rmsRefreshOutput, res.DefaultScale()); err != nil {
		return failure("output metadata", err)
	}
	r.InputStable = terminalAttentionWireRecord(t, "rms_q0", input) == r.Input
	r.Output = terminalAttentionWireRecord(t, "refreshed_q6", out)
	cos, _ := rmsRefreshCoefficients(m.Mod1Poly)
	inv, _ := rmsRefreshCoefficients(*m.Mod1InvPoly)
	for _, channel := range [][2]*rlwe.Ciphertext{{realCT, re}, {imagCT, im}} {
		phase, err := decode(channel[0])
		if err != nil {
			return failure("decode cts", err)
		}
		gain, err := decode(channel[1])
		if err != nil {
			return failure("decode evalmod", err)
		}
		normalizer := float64(rmsRefreshK) * channel[0].Scale.Float64() / m.ScalingFactor().Float64()
		unscale := channel[1].Scale.Float64() / m.ScalingFactor().Float64()
		for i, v := range phase {
			x := v * complex(normalizer, 0)
			if !storiesFinite(real(x)) || !storiesFinite(imag(x)) || !storiesFinite(real(gain[i])) || !storiesFinite(imag(gain[i])) {
				return failure("evalmod diagnostics", fmt.Errorf("nonfinite slot %d", i))
			}
			carry := math.Round(real(x))
			r.MaxInteger = max(r.MaxInteger, math.Abs(carry))
			if int64(carry)%2 != 0 {
				r.OddCarries++
			}
			r.Radius = max(r.Radius, cmplx.Abs(x-complex(carry, 0)))
			r.CtSImag = max(r.CtSImag, math.Abs(imag(x)))
			ref := rmsRefreshPolyValue(real(x), m, cos, inv)
			r.MaxEvalMod = max(r.MaxEvalMod, cmplx.Abs(gain[i]*complex(unscale, 0)-complex(ref, 0)))
		}
	}
	if r.Radius > 1.0/rmsRefreshRatio || r.MaxInteger >= rmsRefreshK {
		return failure("cts domain", fmt.Errorf("radius %.9g, integer %.0f", r.Radius, r.MaxInteger))
	}
	inVec, err := decode(input)
	if err != nil {
		return failure("decode source", err)
	}
	outVec, err := decode(out)
	if err != nil {
		return failure("decode output", err)
	}
	for i, v := range outVec {
		if !storiesFinite(real(v)) || !storiesFinite(imag(v)) || !storiesFinite(real(inVec[i])) || !storiesFinite(imag(inVec[i])) {
			return failure("output accuracy", fmt.Errorf("nonfinite slot %d", i))
		}
		r.InputNoise = max(r.InputNoise, cmplx.Abs(inVec[i]-fit[i]))
		r.RefreshError = max(r.RefreshError, cmplx.Abs(v-inVec[i]))
		if i/terminalAttentionLanes%oddGapHeads == 0 {
			d := v - model[i]
			r.ModelError = max(r.ModelError, math.Abs(real(d)), math.Abs(imag(d)))
		} else {
			r.Guard = max(r.Guard, cmplx.Abs(v))
		}
	}
	if !r.InputStable || r.RefreshError > 1e-3 || r.ModelError > 2e-3 || r.Guard > 5e-4 {
		return failure("output accuracy", fmt.Errorf("complex refresh %.9g, model %.9g, guard %.9g", r.RefreshError, r.ModelError, r.Guard))
	}
	smoke := out.CopyNew()
	v := make([]float64, p.MaxSlots())
	for i := range v {
		v[i] = 0.75
	}
	for level := rmsRefreshOutput; level > 0; level-- {
		multiplier := makeCT(v, level, rlwe.NewScale(res.Q()[level]))
		if err := eval.MulRelin(smoke, multiplier, smoke); err != nil {
			return failure("six-level continuation multiply", err)
		}
		if err := eval.Rescale(smoke, smoke); err != nil {
			return failure("six-level continuation rescale", err)
		}
		if err := projectionIngressMeta(p, smoke, level-1, res.DefaultScale()); err != nil {
			return failure("six-level continuation metadata", err)
		}
	}
	continued, err := decode(smoke)
	if err != nil {
		return failure("decode six-level continuation", err)
	}
	for i, v := range continued {
		if !storiesFinite(real(v)) || !storiesFinite(imag(v)) {
			return failure("six-level continuation", fmt.Errorf("nonfinite slot %d", i))
		}
		r.DepthError = max(r.DepthError, cmplx.Abs(v-outVec[i]*complex(math.Pow(0.75, rmsRefreshOutput), 0)))
	}
	if r.DepthError > 1e-4 {
		return failure("six-level continuation", fmt.Errorf("complex error %.9g", r.DepthError))
	}
	r.Pass = true
	return r
}

func TestBatch172RMSRefreshContinuation(t *testing.T) {
	fixturePath := os.Getenv("MOLLU_B172_FIXTURE")
	mode, receipt := os.Getenv("MOLLU_B172_MODE"), os.Getenv("MOLLU_B172_RECEIPT")
	if fixturePath == "" && mode == "" && receipt == "" {
		t.Skip("requires the frozen B170 fixture and a new B172 output path")
	}
	if fixturePath == "" || receipt == "" || (mode != "screen" && mode != "native") ||
		runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" ||
		(mode == "native" && os.Getenv("GOMEMLIMIT") != "12000MiB") {
		t.Fatal("incomplete B172 experimental configuration")
	}
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	defer out.Close()
	var fixture successorFixture
	fixtureHash := oddGapLoad(t, fixturePath, &fixture)
	if fixtureHash != successorSHA || fixture.Schema != "mollu/batch-170/projected-residual-rms-fixture/v1" || len(fixture.Pairs) != terminalAttentionLanes {
		t.Fatal("detached B171 public RMS boundary")
	}
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	sources := complexPanelSourceHashes(t)
	exeHash := complexPanelFileHash(t, exe)
	protocol := filepath.Join("..", "..", "research", "batches", "172-refresh-continuation-spec.md")
	result := map[string]any{"schema": "mollu/batch-172/rms-refresh-continuation/v1", "mode": mode,
		"input_lineage":      "fresh encryption of the pinned fitted RMS vector, at the B171 output boundary",
		"timing_eligibility": "diagnostic", "fixture_sha256": fixtureHash, "source_sha256": sources,
		"binary_sha256": exeHash, "protocol_sha256": complexPanelFileHash(t, protocol),
		"input_scale_power": 34, "output_scale_power": 34, "log_message_ratio": 3, "scale_down_multiplier": 1,
		"mod_up_multiplier": 8, "cts_correction": 2, "stc_correction": 0.5, "residual_q": rmsRefreshResidual,
		"unmodified_ratio256_scale_down_scale_up_ratio": fmt.Sprintf("%d/%d", rmsRefreshQ0, uint64(1<<42)),
		"unmodified_ratio8_period":                      0.5,
		"go":                                            runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"),
	}
	var profiles []map[string]any
	accepted := -1
	var selected bootstrapping.Parameters
	params := []rmsRefreshProfile{{2, 3}, {2, 5}, {3, 5}}
	for i, profile := range params {
		config, err := rmsRefreshParameters(14, 13, profile)
		checkSignedCKKSError(t, err)
		m, err := mod1.NewParametersFromLiteral(config.BootstrappingParameters, config.Mod1ParametersLiteral)
		checkSignedCKKSError(t, err)
		report, pass, err := rmsRefreshScreen(config, m, fixture)
		checkSignedCKKSError(t, err)
		report["profile"] = profile
		report["price"] = rmsRefreshPrice(config, rmsRefreshCaps(config))
		profiles = append(profiles, report)
		t.Logf("scalar screen %d (%d double, inverse %d) %v %v", i, profile.Angles, profile.Inverse, pass, report["cohorts"])
		if accepted == -1 && pass {
			accepted, selected = i, config
		}
	}
	result["profiles"], result["selected_index"] = profiles, accepted
	if accepted >= 0 {
		n15 := make([]map[string]any, 0, 2)
		for _, slots := range []int{13, 14} {
			config, err := rmsRefreshParameters(15, slots, params[accepted])
			checkSignedCKKSError(t, err)
			n15 = append(n15, rmsRefreshPrice(config, rmsRefreshCaps(config)))
		}
		result["n32768_modeled_prices"] = n15
	}
	status := "screened"
	nativePass := false
	if mode == "native" {
		status = "blocked by finite scalar screen"
		if accepted >= 0 {
			caps := rmsRefreshCaps(selected)
			if rmsRefreshPrice(selected, caps)["coefficient_key_bytes"].(int64) > rmsRefreshKeyLimit {
				status = "blocked by frozen key budget"
			} else {
				status = "native executed"
				p := selected.BootstrappingParameters
				result["realized_secret_distributions"] = map[string]any{"dense": p.Xs(), "error": p.Xe(),
					"sparse_weight": selected.EphemeralSecretWeight, "sparse_signs": "random", "compensation": "public DFT factors"}
				keyCPU, keyWall := mvbCPU(t), time.Now()
				dense := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
				keys, err := rmsRefreshIssue(selected, dense, caps)
				checkSignedCKKSError(t, err)
				result["key_issuance_cpu_ns"], result["key_issuance_wall_ns"] = mvbCPU(t)-keyCPU, time.Since(keyWall).Nanoseconds()
				bank := terminalAttentionWireRecord(t, "bootstrapping_key_union", keys)
				result["serialized_refresh_bank"] = bank
				prepareCPU, prepareWall := mvbCPU(t), time.Now()
				eval, err := bootstrapping.NewEvaluator(selected, keys)
				checkSignedCKKSError(t, err)
				result["dft_prepare_cpu_ns"], result["dft_prepare_wall_ns"] = mvbCPU(t)-prepareCPU, time.Since(prepareWall).Nanoseconds()
				cts, err := rmsRefreshCheckMatrix(eval.C2SDFTMatrix, p, keys)
				checkSignedCKKSError(t, err)
				stc, err := rmsRefreshCheckMatrix(eval.S2CDFTMatrix, p, keys)
				checkSignedCKKSError(t, err)
				result["prepared_cts_coefficient_bytes"], result["prepared_stc_coefficient_bytes"] = cts, stc
				warm := rmsRefreshPacketRun(t, eval, dense, []successorRow{fixture.Warmup})
				packet := rmsRefreshPacketRun(t, eval, dense, fixture.Pairs)
				result["warmup"], result["packet"] = warm, packet
				nativePass = warm.Pass && packet.Pass
				t.Logf("native warmup error %.9g: %s; packet %.9g: %s", warm.ModelError, warm.Failure, packet.ModelError, packet.Failure)
			}
		}
	}
	peak := int64(signedCKKSProcessUsage(t).Maxrss)
	if runtime.GOOS == "linux" {
		peak *= 1024
	}
	result["whole_worker_peak_rss_bytes"], result["native_pass"], result["disposition"] = peak, nativePass, status
	unchanged := maps.Equal(sources, complexPanelSourceHashes(t)) && exeHash == complexPanelFileHash(t, exe)
	result["unchanged_during_execution"] = unchanged
	w := json.NewEncoder(out)
	w.SetIndent("", "  ")
	checkSignedCKKSError(t, w.Encode(result))
	if !unchanged || (mode == "native" && !nativePass) {
		t.Error("B172 receipt records a failed, blocked or changed native experiment")
	}
}
