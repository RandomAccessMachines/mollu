package refresh

import (
	"bytes"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/cmplx"
	"reflect"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
)

type precisionStage struct {
	Level    int    `json:"level"`
	LogSlots int    `json:"log_slots"`
	Scale    string `json:"scale"`
}

type precisionStages map[string]precisionStage

type precisionStageMetrics struct {
	Fixture                   string  `json:"fixture"`
	InputMagnitude            float64 `json:"max_input_complex_magnitude"`
	Admissible                bool    `json:"admissible"`
	InputEncodingNoise        float64 `json:"input_error_complex_linf_message_units"`
	ScaleDownExactModQ0       bool    `json:"scale_down_phase_matches_integer_multiplication_mod_q0"`
	ModRaiseResidue           float64 `json:"mod_raise_phase_mod_period_residual_linf"`
	CoeffsToSlots             float64 `json:"coeffs_to_slots_normalized_argument_residual_linf"`
	EvalMod                   float64 `json:"evalmod_normalized_polynomial_eval_residual_linf"`
	SlotsToCoeffs             float64 `json:"slots_to_coeffs_complex_linf_message_units"`
	Output                    float64 `json:"output_complex_linf_message_units"`
	MaxIntegerPart            float64 `json:"max_abs_integer_part_of_raw_argument"`
	MaxPrincipalDistance      float64 `json:"max_complex_distance_to_nearest_real_integer"`
	FirstRawArgument          float64 `json:"first_raw_argument_real"`
	FirstRawArgumentImaginary float64 `json:"first_raw_argument_imaginary"`
	FirstHalfDistance         float64 `json:"first_raw_argument_distance_to_half_integer"`
	FirstOutputReal           float64 `json:"first_output_real_message_units"`
	FirstOutputImaginary      float64 `json:"first_output_imaginary_message_units"`
	StagedBootstrapAgreement  float64 `json:"staged_vs_stock_bootstrap_complex_linf"`
}

type precisionStageReceipt struct {
	Schema         string                  `json:"schema"`
	ProfileSHA256  string                  `json:"profile_sha256"`
	GoVersion      string                  `json:"go_version"`
	GOOS           string                  `json:"goos"`
	GOArch         string                  `json:"goarch"`
	Stages         precisionStages         `json:"stages"`
	Samples        []precisionStageMetrics `json:"samples"`
	Classification string                  `json:"classification"`
}

func precisionSnapshot(ct *rlwe.Ciphertext) precisionStage {
	return precisionStage{ct.Level(), ct.LogSlots(), precisionScale(ct.Scale)}
}

// Independently derive the actual rounded level-zero ScaleDown multiplier.
// Level zero uses integer multiplication and scale metadata, not a rescale.
func precisionScaleDownFactor(q0 uint64, scale rlwe.Scale, logRatio int) *big.Int {
	q := new(big.Rat).SetUint64(q0)
	s, _ := scale.Value.Rat(nil)
	s.Mul(s, new(big.Rat).SetInt(new(big.Int).Lsh(big.NewInt(1), uint(logRatio))))
	q.Quo(q, s)
	q.Add(q, big.NewRat(1, 2))
	return new(big.Int).Quo(q.Num(), q.Denom())
}

func precisionDecode(t *testing.T, ct *rlwe.Ciphertext, encoder *ckks.Encoder, decryptor *rlwe.Decryptor, logSlots int) []complex128 {
	t.Helper()
	// Sparse CtS preserves the circuit's dimensions metadata while its
	// plaintext uses a wider layout for the two real channels.
	pt := decryptor.DecryptNew(ct)
	pt.LogDimensions.Cols = logSlots
	values := make([]complex128, 1<<logSlots)
	if err := encoder.Decode(pt, values); err != nil {
		t.Fatal(err)
	}
	return values
}

func precisionCoefficients(ct *rlwe.Ciphertext, p ckks.Parameters, decryptor *rlwe.Decryptor) []*big.Int {
	pt := decryptor.DecryptNew(ct)
	q := p.RingQ().AtLevel(pt.Level())
	if pt.IsNTT {
		q.INTT(pt.Value, pt.Value)
	}
	if pt.IsMontgomery {
		q.IMForm(pt.Value, pt.Value)
	}
	values := make([]*big.Int, q.N())
	for i := range values {
		values[i] = new(big.Int)
	}
	q.PolyToBigintCentered(pt.Value, 1, values)
	return values
}

func precisionError(t *testing.T, stage string, got, want []complex128, tolerance float64) float64 {
	t.Helper()
	report, err := prefixSlotErrors(got, want, tolerance)
	if err != nil {
		t.Fatalf("%s: %v", stage, err)
	}
	return report.Max
}

func precisionRat64(numerator, denominator *big.Int) float64 {
	f64, _ := new(big.Rat).SetFrac(numerator, denominator).Float64()
	return f64
}

// Compare retained ModRaise phase to the actual ScaleDown phase modulo the
// raised period. This measures the bridge, raise rounding, and Trace together.
// It neither assumes exact representative lifting nor a particular wrap law.
func precisionModRaiseResidual(original, lifted []*big.Int, q0, scalar uint64, gap int) float64 {
	multiplier := new(big.Int).SetUint64(scalar)
	period := new(big.Int).Mul(new(big.Int).SetUint64(q0), multiplier)
	maxAbs := new(big.Int)
	for j := range lifted {
		if j%gap != 0 {
			continue
		}
		expected := new(big.Int).Mul(original[j], multiplier)
		residual := new(big.Int).Sub(lifted[j], expected)
		residual.Mod(residual, period)
		if twice := new(big.Int).Lsh(new(big.Int).Set(residual), 1); twice.Cmp(period) > 0 {
			residual.Sub(residual, period)
		}
		residual.Abs(residual)
		if residual.Cmp(maxAbs) > 0 {
			maxAbs.Set(residual)
		}
	}
	return precisionRat64(maxAbs, period)
}

// Use the stored coefficients and actual double-angle constants, evaluated
// with ordinary complex128 arithmetic solely for empirical correspondence.
func precisionPolynomial(m mod1.Parameters, argument complex128, constants []float64) complex128 {
	var prev, curr complex128 = 1, argument
	var result complex128
	for i, coefficient := range m.Mod1Poly.Coeffs {
		if i == 0 {
			if coefficient != nil {
				result = coefficient.Complex128()
			}
			continue
		}
		if coefficient != nil {
			result += coefficient.Complex128() * curr
		}
		prev, curr = curr, 2*argument*curr-prev
	}
	for _, constant := range constants {
		result = 2*result*result - complex(constant, 0)
	}
	return result
}

func precisionCheckBoundary(raw complex128, aligned bool) error {
	if !asymmetricFinite(real(raw)) || !asymmetricFinite(imag(raw)) {
		return fmt.Errorf("nonfinite reconstructed wrapping coordinate")
	}
	principal := real(raw) - math.Round(real(raw))
	want := 0.0
	if aligned {
		want = 0.5
	}
	if math.Abs(math.Abs(principal)-want) > 2e-7 || math.Abs(imag(raw)) > 2e-7 {
		return fmt.Errorf("raw argument %v does not instantiate the desired residue radius %.1f", raw, want)
	}
	return nil
}

func precisionRunFixture(t *testing.T, eval *bootstrapping.Evaluator, input *rlwe.Ciphertext, want []complex128, decrypt *rlwe.Decryptor,
	name string, admissible bool) (precisionStageMetrics, precisionStages, uint64) {
	t.Helper()
	p := eval.BootstrappingParameters
	m := eval.Mod1Parameters
	slots := len(want)
	enc := ckks.NewEncoder(p)
	stages := precisionStages{}
	metrics := precisionStageMetrics{Fixture: name, Admissible: admissible}
	for _, v := range want {
		metrics.InputMagnitude = math.Max(metrics.InputMagnitude, cmplx.Abs(v))
	}
	inputGate := math.MaxFloat64
	if admissible {
		inputGate = 2e-7
	}
	metrics.InputEncodingNoise = precisionError(t, "input slot encoding and encryption", precisionDecode(t, input, enc, decrypt, input.LogSlots()), want, inputGate)

	scaled, _, err := eval.ScaleDown(input.CopyNew())
	if err != nil {
		t.Fatal(err)
	}
	q0 := p.Q()[0]
	factor := precisionScaleDownFactor(q0, input.Scale, precisionLogMessageRatio)
	wantScale := input.Scale.Mul(rlwe.NewScale(factor))
	if scaled.Level() != 0 || !scaled.Scale.Equal(wantScale) || precisionScale(scaled.Scale) == precisionScale(input.Scale) {
		t.Fatalf("ScaleDown realized %v instead of the explicit ratio-%d metadata", precisionSnapshot(scaled), precisionLogMessageRatio)
	}
	stages["scale_down"] = precisionSnapshot(scaled)
	before := precisionCoefficients(input, p, decrypt)
	phase := precisionCoefficients(scaled, p, decrypt)
	modulus := new(big.Int).SetUint64(q0)
	for j := range before {
		difference := new(big.Int).Mul(before[j], factor)
		difference.Sub(difference, phase[j])
		if difference.Mod(difference, modulus).Sign() != 0 {
			t.Fatalf("ScaleDown phase coefficient %d disagrees modulo q0", j)
		}
	}
	metrics.ScaleDownExactModQ0 = true

	raiseScalar := precisionRaiseScalar(m, scaled.Scale)
	raised, err := eval.ModUp(scaled)
	raised = must(t, raised, err)
	stages["mod_raise"] = precisionSnapshot(raised)
	lifted := precisionCoefficients(raised, p, decrypt)
	gap := p.N() / (2 * slots)
	metrics.ModRaiseResidue = precisionModRaiseResidual(phase, lifted, q0, raiseScalar, gap)
	if !asymmetricFinite(metrics.ModRaiseResidue) || metrics.ModRaiseResidue > 2e-7 {
		t.Fatalf("ModRaise modulo scaled period residual %.3g", metrics.ModRaiseResidue)
	}

	cts, separateImag, err := eval.CoeffsToSlots(raised)
	cts = must(t, cts, err)
	if separateImag != nil || cts.LogSlots() != input.LogSlots() {
		t.Fatal("unexpected sparse CoeffsToSlots real/imag repack")
	}
	stages["coeffs_to_slots"] = precisionSnapshot(cts)
	ctsSlots := precisionDecode(t, cts, enc, decrypt, input.LogSlots()+1)
	evalScale := m.ScalingFactor()
	reset := cts.Scale.Float64() / evalScale.Float64()
	ctsMultiplier, _ := eval.CoeffsToSlotsParameters.Scaling.Float64()
	wantRaw, actualRaw := make([]complex128, len(ctsSlots)), make([]complex128, len(ctsSlots))
	for j, value := range ctsSlots {
		var coefficient float64
		coefficient, _ = new(big.Float).SetInt(lifted[j*gap]).Float64()
		wantRaw[j] = complex(coefficient*ctsMultiplier*m.K/evalScale.Float64(), 0)
		actualRaw[j] = value * complex(reset*m.K, 0)
	}
	// Each sparse output channel uses bit-reversed coefficient ordering for
	// the default DFT layout. StC undoes that permutation before the FFT.
	if eval.CoeffsToSlotsParameters.BitReversed || eval.SlotsToCoeffsParameters.BitReversed {
		t.Fatal("changed DFT ordering requires a new coordinate reference")
	}
	utils.BitReverseInPlaceSlice(wantRaw[:slots], slots)
	utils.BitReverseInPlaceSlice(wantRaw[slots:], slots)
	metrics.CoeffsToSlots = precisionError(t, "normalized CtS vs raised phase coefficients", actualRaw, wantRaw, 2e-7)
	for _, raw := range actualRaw {
		nearest := math.Round(real(raw))
		metrics.MaxIntegerPart = math.Max(metrics.MaxIntegerPart, math.Abs(nearest))
		metrics.MaxPrincipalDistance = math.Max(metrics.MaxPrincipalDistance, cmplx.Abs(raw-complex(nearest, 0)))
	}
	metrics.FirstRawArgument = real(actualRaw[0])
	metrics.FirstRawArgumentImaginary = imag(actualRaw[0])
	metrics.FirstHalfDistance = math.Abs(math.Abs(real(actualRaw[0])-math.Round(real(actualRaw[0]))) - 0.5)
	if admissible {
		if metrics.MaxIntegerPart >= m.K || metrics.MaxPrincipalDistance > 1/m.MessageRatio()+2e-7 {
			t.Fatalf("admissible sample left the observed normalized domain: max integer %.1f, radius %.9g", metrics.MaxIntegerPart, metrics.MaxPrincipalDistance)
		}
	} else if err := precisionCheckBoundary(actualRaw[0], name == "aligned_half_wrap"); err != nil {
		t.Fatal(err)
	}

	offset, _ := precisionChebyshevOffset(m).Float64()
	constants := precisionSquares(m)
	wantPolynomial := make([]complex128, len(actualRaw))
	for i, raw := range actualRaw {
		wantPolynomial[i] = precisionPolynomial(m, raw/complex(m.K, 0)+complex(offset, 0), constants)
	}
	evaluated, err := eval.EvalMod(cts)
	evaluated = must(t, evaluated, err)
	stages["eval_mod"] = precisionSnapshot(evaluated)
	evalSlots := precisionDecode(t, evaluated, enc, decrypt, input.LogSlots()+1)
	actualPolynomial := make([]complex128, len(evalSlots))
	for i, x := range evalSlots {
		actualPolynomial[i] = x * complex(evaluated.Scale.Float64()/evalScale.Float64(), 0)
	}
	metrics.EvalMod = precisionError(t, "EvalMod vs executed coefficient and normalization recipe", actualPolynomial, wantPolynomial, 2e-6)

	// The sparse StC matrix packs the two extracted real channels and then
	// applies the CKKS special FFT. Compare to this plaintext operation.
	stcReference := make([]complex128, slots)
	stcMultiplier, _ := eval.SlotsToCoeffsParameters.Scaling.Float64()
	for i := range stcReference {
		stcReference[i] = (evalSlots[i] + 1i*evalSlots[i+slots]) * complex(stcMultiplier, 0)
	}
	utils.BitReverseInPlaceSlice(stcReference, slots)
	if err := enc.FFT(stcReference, input.LogSlots()); err != nil {
		t.Fatal(err)
	}
	staged, err := eval.SlotsToCoeffs(evaluated, nil)
	staged = must(t, staged, err)
	stages["slots_to_coeffs"] = precisionSnapshot(staged)
	stagedSlots := precisionDecode(t, staged, enc, decrypt, input.LogSlots())
	metrics.SlotsToCoeffs = precisionError(t, "StC vs plaintext packed special FFT", stagedSlots, stcReference, 2e-8)

	refreshed, err := eval.Bootstrap(input.CopyNew())
	refreshed = must(t, refreshed, err)
	stages["bootstrap"] = precisionSnapshot(refreshed)
	if refreshed.Level() != eval.ResidualParameters.MaxLevel() || !refreshed.Scale.Equal(eval.ResidualParameters.DefaultScale()) || refreshed.LogSlots() != input.LogSlots() || refreshed.Degree() != 1 {
		t.Fatalf("unexpected final bootstrap shape %v", stages["bootstrap"])
	}
	got := precisionDecode(t, refreshed, enc, decrypt, input.LogSlots())
	metrics.FirstOutputReal, metrics.FirstOutputImaginary = real(got[0]), imag(got[0])
	metrics.StagedBootstrapAgreement = precisionError(t, "explicit stages vs stock bootstrap", got, stagedSlots, 1e-10)
	outputGate := math.MaxFloat64
	if admissible {
		outputGate = precisionSampleTolerance
	}
	metrics.Output = precisionError(t, "sampled bootstrap output", got, want, outputGate)
	return metrics, stages, raiseScalar
}

func TestCertifiedPrecisionBootstrap(t *testing.T) {
	params, err := precisionParameters(precisionLiteral())
	params = must(t, params, err)
	residual := params.ResidualParameters
	sk := rlwe.NewKeyGenerator(residual).GenSecretKeyNew()
	keys, dense, err := params.GenEvaluationKeys(sk)
	keys = must(t, keys, err)
	eval, err := bootstrapping.NewEvaluator(params, keys)
	eval = must(t, eval, err)
	decryptor := rlwe.NewDecryptor(params.BootstrappingParameters, dense)
	enc, encryptor := ckks.NewEncoder(residual), rlwe.NewEncryptor(residual, sk)
	scale := residual.DefaultScale()
	q0 := residual.Q()[0]
	scaleDownFactor := precisionScaleDownFactor(q0, scale, precisionLogMessageRatio)
	half := float64(q0) / (2 * scale.Mul(rlwe.NewScale(scaleDownFactor)).Float64())
	legacy := float64(q0) / (2 * scale.Float64())
	logSlots := params.CoeffsToSlotsParameters.LogSlots
	slots := 1 << logSlots
	var ordered precisionStages
	var multiplier uint64
	var samples []precisionStageMetrics
	fixtures := []struct {
		name       string
		admissible bool
		value      func(int) complex128
	}{
		{"constant", true, func(i int) complex128 { return complex(0.25, -0.5) }},
		{"unit_complex_domain_extreme", true, func(i int) complex128 { return [4]complex128{1, 1i, -1, -1i}[i%4] }},
		{"waveform", true, func(i int) complex128 {
			if i == 0 {
				return 1
			}
			if i == 1 {
				return -1
			}
			return complex(math.Sin(2*math.Pi*float64(i)/float64(slots)+0.3), 0)
		}},
		{"aligned_half_wrap", false, func(i int) complex128 { return complex(half, 0) }},
		{"legacy_input_scale_midpoint", false, func(i int) complex128 { return complex(legacy, 0) }},
	}
	for _, fixture := range fixtures {
		clear := make([]complex128, slots)
		for i := range clear {
			clear[i] = fixture.value(i)
		}
		pt := ckks.NewPlaintext(residual, 0)
		pt.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
		if err := enc.Encode(clear, pt); err != nil {
			t.Fatal(err)
		}
		input, err := encryptor.EncryptNew(pt)
		input = must(t, input, err)
		metrics, stages, raise := precisionRunFixture(t, eval, input, clear, decryptor, fixture.name, fixture.admissible)
		if ordered == nil {
			ordered, multiplier = stages, raise
		} else if !reflect.DeepEqual(ordered, stages) || multiplier != raise {
			t.Fatal("fixture changed output scales or active levels")
		}
		t.Logf("%s: raw argument %+.10g, half distance %.3g, final sample error %.3g", fixture.name, metrics.FirstRawArgument, metrics.FirstHalfDistance, metrics.Output)
		samples = append(samples, metrics)
	}
	profile := precisionProfile(t, eval, keys, ordered, multiplier)
	receipt := precisionStageReceipt{"mollu-ckks-precision-stages/v1", profile.BodySHA256, runtime.Version(), runtime.GOOS, runtime.GOARCH,
		ordered, samples, "empirical correspondence, one realized key draw; no uniform or failure-probability certificate"}
	precisionEvidence(t, profile, receipt)

	// Exercise the independent live-profile check even if a changed archive is
	// rehashed. It must disagree with the actual initialized Lattigo polynomial.
	var altered map[string]any
	decoder := json.NewDecoder(bytes.NewReader(profile.Body))
	decoder.UseNumber()
	if err := decoder.Decode(&altered); err != nil {
		t.Fatal(err)
	}
	altered["evalmod"].(map[string]any)["coefficients_real"].([]any)[0] = "0"
	wrong := profile
	var marshalErr error
	wrong.Body, marshalErr = json.Marshal(altered)
	wrong.Body = must(t, wrong.Body, marshalErr)
	wrong.BodySHA256 = precisionHash(wrong.Body)
	if validatePrecisionProfile(wrong, profile) == nil {
		t.Fatal("accepted a rehashed altered polynomial")
	}
}

func TestPrecisionStageContractsRejectInvalid(t *testing.T) {
	literal := precisionLiteral()
	literal.LogMessageRatio = nil
	if _, err := precisionParameters(literal); err == nil {
		t.Fatal("accepted an implicit message ratio")
	}
	wrong := 15
	literal.LogMessageRatio = &wrong
	if _, err := precisionParameters(literal); err == nil {
		t.Fatal("accepted the audited model's mismatched ratio")
	}
	if err := precisionCheckBoundary(64+2e-8, true); err == nil {
		t.Fatal("an integer argument passed the half-wrap check")
	}
	if err := precisionCheckBoundary(3.5+2e-8, true); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []complex128{complex(math.NaN(), 0), complex(0, math.Inf(1)), complex(math.Inf(-1), math.NaN())} {
		if _, err := prefixSlotErrors([]complex128{0, bad}, []complex128{0, 0}, precisionSampleTolerance); err == nil {
			t.Fatalf("accepted nonfinite observed slot %v", bad)
		}
		if _, err := prefixSlotErrors([]complex128{0, 0}, []complex128{bad, 0}, precisionSampleTolerance); err == nil {
			t.Fatalf("accepted nonfinite reference slot %v", bad)
		}
	}
}
