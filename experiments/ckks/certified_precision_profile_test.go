package refresh

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"os"
	"path/filepath"
	"runtime"
	"sort"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	precisionAuditBaseline   = "32726dc24c1d9084375489f883c11f2131a2688b"
	precisionProfileSchema   = "mollu-ckks-precision-profile/v1"
	precisionProfileName     = "batch-021-realized-profile.json"
	precisionStageName       = "batch-021-realized-stages.json"
	precisionLogMessageRatio = 8
	precisionSampleTolerance = 2e-4
)

type precisionProfileEnvelope struct {
	Schema            string            `json:"schema"`
	SourceRevision    string            `json:"source_revision"`
	SourceFilesSHA256 map[string]string `json:"source_files_sha256"`
	BodySHA256        string            `json:"body_sha256"`
	Body              json.RawMessage   `json:"body"`
}

func precisionLiteral() bootstrapping.ParametersLiteral {
	return bootstrapping.ParametersLiteral{
		LogN:                  utils.Pointy(11),
		LogP:                  []int{61, 61},
		Xs:                    ring.Ternary{H: 64},
		EphemeralSecretWeight: utils.Pointy(32),
		LogSlots:              utils.Pointy(6),
		LogMessageRatio:       utils.Pointy(precisionLogMessageRatio),
	}
}

func precisionParameters(literal bootstrapping.ParametersLiteral) (bootstrapping.Parameters, error) {
	if literal.LogMessageRatio == nil || *literal.LogMessageRatio != precisionLogMessageRatio {
		return bootstrapping.Parameters{}, fmt.Errorf("precision profile requires explicit LogMessageRatio=%d", precisionLogMessageRatio)
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 11, LogQ: []int{55, 40, 40, 40}, LogP: []int{61},
		LogDefaultScale: 40, RingType: ring.Standard, Xs: ring.Ternary{H: 64},
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	return bootstrapping.NewParametersFromLiteral(params, literal)
}

func precisionExactFloat(value *big.Float) string {
	rational, _ := value.Rat(nil)
	return rational.RatString()
}

func precisionExact64(value float64) string {
	return new(big.Rat).SetFloat64(value).RatString()
}

func precisionScale(scale rlwe.Scale) string {
	return precisionExactFloat(&scale.Value)
}

func precisionHash(value []byte) string {
	digest := sha256.Sum256(value)
	return hex.EncodeToString(digest[:])
}

func precisionSquares(m mod1.Parameters) []float64 {
	out := make([]float64, m.DoubleAngle)
	x := m.Sqrt2Pi
	for i := range out {
		x *= x
		out[i] = x
	}
	return out
}

// The prepared evaluator adds this offset after resetting the CtS scale.
func precisionChebyshevOffset(m mod1.Parameters) *big.Float {
	diameter := new(big.Float).Sub(&m.Mod1Poly.B, &m.Mod1Poly.A)
	diameter.Mul(diameter, new(big.Float).SetFloat64(m.IntervalShrinkFactor()))
	return diameter.Quo(new(big.Float).SetFloat64(-0.5), diameter)
}

func precisionRaiseScalar(m mod1.Parameters, scaled rlwe.Scale) uint64 {
	ratio := (m.ScalingFactor().Float64() / m.MessageRatio()) / scaled.Float64()
	if ratio > 1 {
		return uint64(math.Round(ratio))
	}
	return 1
}

func precisionDFT(d dft.MatrixLiteral) map[string]any {
	return map[string]any{
		"level_q": d.LevelQ, "level_p": d.LevelP, "log_slots": d.LogSlots,
		"factorization_levels": d.Levels, "format": d.Format, "bit_reversed": d.BitReversed,
		"log_bsgs_ratio": d.LogBSGSRatio, "scaling": precisionExactFloat(d.Scaling),
	}
}

func precisionErrorDistribution(x ring.DistributionParameters) map[string]string {
	g := x.(ring.DiscreteGaussian)
	return map[string]string{"kind": "discrete Gaussian", "sigma": precisionExact64(g.Sigma), "support_cutoff": precisionExact64(g.Bound)}
}

func precisionKeyInventory(p ckks.Parameters, keys *bootstrapping.EvaluationKeys) []map[string]any {
	one := func(family, payload, target string, key *rlwe.EvaluationKey) map[string]any {
		rowSamples := 0
		for _, digits := range key.Value {
			rowSamples += len(digits)
		}
		return map[string]any{
			"family": family, "payload": payload, "target_distribution_id": target,
			"q": p.Q()[:key.LevelQ()+1], "p": p.P()[:key.LevelP()+1],
			"q_level": key.LevelQ(), "p_level": key.LevelP(), "rns_rows": len(key.Value),
			"row_samples": rowSamples, "base_two_decomposition": key.BaseTwoDecomposition,
			"error_distribution_id": "bootstrap_keys",
			"mask_distribution":     "uniform over the active QP basis",
			"sample_scope":          "one issued key reused across the fixtures; no joint independence assumption",
		}
	}
	lowBridge := one("dense-to-sparse", "linear dense secret", "ephemeral", keys.EvkDenseToSparse)
	lowBridge["error_distribution_id"] = "low_bridge"
	out := []map[string]any{
		lowBridge,
		one("sparse-to-dense", "linear ephemeral secret", "dense", keys.EvkSparseToDense),
		one("relinearization", "square of dense secret", "dense", &keys.RelinearizationKey.EvaluationKey),
	}
	gals := make([]uint64, 0, len(keys.GaloisKeys))
	for gal := range keys.GaloisKeys {
		gals = append(gals, gal)
	}
	sort.Slice(gals, func(i, j int) bool { return gals[i] < gals[j] })
	for _, gal := range gals {
		row := one("galois", "linear dense secret", "dense", &keys.GaloisKeys[gal].EvaluationKey)
		row["target_secret"] = "inverse automorphism of dense"
		row["galois_element"] = gal
		out = append(out, row)
	}
	return out
}

func precisionProfile(t *testing.T, eval *bootstrapping.Evaluator, keys *bootstrapping.EvaluationKeys, stages precisionStages, raiseScalar uint64) precisionProfileEnvelope {
	t.Helper()
	params := eval.ResidualParameters
	p := eval.BootstrappingParameters
	m := eval.Mod1Parameters
	if m.LogMessageRatio != precisionLogMessageRatio || m.Mod1Type != mod1.CosDiscrete || m.Mod1Poly.Basis != bignum.Chebyshev || m.Mod1InvPoly != nil {
		t.Fatal("unexpected backend EvalMod profile")
	}
	coeffsReal, coeffsImag := make([]string, len(m.Mod1Poly.Coeffs)), make([]string, len(m.Mod1Poly.Coeffs))
	for i, c := range m.Mod1Poly.Coeffs {
		coeffsReal[i], coeffsImag[i] = "0", "0"
		if c != nil {
			coeffsReal[i], coeffsImag[i] = precisionExactFloat(c[0]), precisionExactFloat(c[1])
		}
	}
	valueScale := m.ScalingFactor()
	constants := precisionSquares(m)
	constantRatios := make([]string, len(constants))
	for i, x := range constants {
		constantRatios[i] = precisionExact64(x)
	}
	q0 := new(big.Rat).SetUint64(p.Q()[0])
	defaultScale := params.DefaultScale()
	inputScale, _ := defaultScale.Value.Rat(nil)
	scaleDown, _ := new(big.Rat).SetString(stages["scale_down"].Scale)
	ctsMultiplier, _ := eval.CoeffsToSlotsParameters.Scaling.Rat(nil)
	evalScale, _ := valueScale.Value.Rat(nil)
	coefNormalization := new(big.Rat).Mul(ctsMultiplier, new(big.Rat).SetFloat64(m.K))
	coefNormalization.Mul(coefNormalization, new(big.Rat).SetUint64(raiseScalar))
	coefNormalization.Quo(coefNormalization, evalScale)
	modelBody := map[string]any{
		"backend": "lattigo/v6.2.0", "profile_id": "batch-021-logn11-ratio8",
		"log_n": p.LogN(), "log_slots": eval.CoeffsToSlotsParameters.LogSlots,
		"repacked_decode_log_slots": eval.CoeffsToSlotsParameters.LogSlots + 1,
		"residual_q":                params.Q(), "residual_p": params.P(), "bootstrap_q": p.Q(), "bootstrap_p": p.P(),
		"input_level": 0, "input_scale": inputScale.RatString(),
		"input_q0_over_scale": new(big.Rat).Quo(q0, inputScale).RatString(),
		"scale_down_scale":    scaleDown.RatString(), "mod_raise_scale": stages["mod_raise"].Scale,
		"mod_raise_scalar": raiseScalar, "cts_scale": stages["coeffs_to_slots"].Scale,
		"cts_multiplier": ctsMultiplier.RatString(), "stc_multiplier": precisionExactFloat(eval.SlotsToCoeffsParameters.Scaling),
		"coefficient_wrap_factor":    new(big.Rat).Mul(coefNormalization, q0).RatString(),
		"coefficient_message_factor": new(big.Rat).Mul(coefNormalization, scaleDown).RatString(),
		"output_level":               stages["bootstrap"].Level, "output_scale": stages["bootstrap"].Scale,
		"input_contract": map[string]any{
			"coordinate_system":          "complex CKKS slots",
			"max_complex_slot_magnitude": "1", "ideal_coefficient_magnitude_bound": "1",
		},
		"output_contract": map[string]any{
			"max_sampled_complex_error": precisionExact64(precisionSampleTolerance),
			"norm":                      "maximum complex magnitude over slots",
		},
		"evalmod": map[string]any{
			"log_message_ratio": m.LogMessageRatio, "k": int(m.K),
			"declared_degree": eval.Mod1ParametersLiteral.Mod1Degree, "executed_degree": m.Mod1Poly.Degree(),
			"basis": "chebyshev", "interval": []string{precisionExactFloat(&m.Mod1Poly.A), precisionExactFloat(&m.Mod1Poly.B)},
			"coefficients_real": coeffsReal, "coefficients_imag": coeffsImag,
			"input_scale_for_mod1": precisionScale(valueScale), "chebyshev_offset": precisionExactFloat(precisionChebyshevOffset(m)),
			"argument_from_decoded_cts": "decoded_cts * cts_scale / input_scale_for_mod1 + chebyshev_offset",
			"q_diff":                    precisionExact64(m.QDiff),
			"q_div":                     precisionExact64(math.Min(1, valueScale.Float64()/math.Exp2(math.Round(math.Log2(float64(p.Q()[0])))))),
			"double_angle":              m.DoubleAngle, "double_angle_constants": constantRatios,
			"sqrt_2pi": precisionExact64(m.Sqrt2Pi), "inverse_degree": 0,
		},
		"dft":    map[string]any{"cts": precisionDFT(eval.CoeffsToSlotsParameters), "stc": precisionDFT(eval.SlotsToCoeffsParameters)},
		"stages": stages,
		"keys":   precisionKeyInventory(p, keys),
		"secret_distributions": map[string]any{
			"dense":     map[string]any{"weight": params.Xs().(ring.Ternary).H, "placement": "uniform fixed-size support", "signs": "independent fair signs"},
			"ephemeral": map[string]any{"weight": eval.EphemeralSecretWeight, "placement": "uniform fixed-size support", "signs": "independent fair signs"},
		},
		"error_distributions": map[string]any{
			"residual_encryption": precisionErrorDistribution(params.Xe()),
			"bootstrap_keys":      precisionErrorDistribution(p.Xe()),
			"low_bridge":          precisionErrorDistribution(rlwe.DefaultXe),
		},
	}
	body, err := json.Marshal(modelBody)
	body = must(t, body, err)
	files := map[string]string{}
	for _, name := range []string{"certified_precision_test.go", "certified_precision_profile_test.go", "go.mod", "go.sum"} {
		source, err := os.ReadFile(name)
		files[name] = precisionHash(must(t, source, err))
	}
	return precisionProfileEnvelope{precisionProfileSchema, precisionAuditBaseline, files, precisionHash(body), body}
}

func validatePrecisionProfile(archived, realized precisionProfileEnvelope) error {
	if archived.Schema != realized.Schema || archived.SourceRevision != realized.SourceRevision || len(archived.SourceFilesSHA256) != len(realized.SourceFilesSHA256) {
		return fmt.Errorf("incompatible precision profile or audit source")
	}
	for file, want := range realized.SourceFilesSHA256 {
		if archived.SourceFilesSHA256[file] != want {
			return fmt.Errorf("stale precision profile source %s", file)
		}
	}
	var canonical bytes.Buffer
	if err := json.Compact(&canonical, archived.Body); err != nil {
		return fmt.Errorf("invalid precision profile body: %w", err)
	}
	if archived.BodySHA256 != precisionHash(canonical.Bytes()) || archived.BodySHA256 != realized.BodySHA256 {
		return fmt.Errorf("archived precision parameters or polynomial differ from the realized Go profile")
	}
	return nil
}

func precisionEvidence(t *testing.T, profile precisionProfileEnvelope, receipt precisionStageReceipt) {
	t.Helper()
	profileName, stageName := precisionProfileName, precisionStageName
	if runtime.GOARCH == "amd64" {
		// The pinned Go math implementation realizes a different binary64
		// double-angle root on AMD64, changing the scaled coefficients.
		profileName = "batch-021-realized-profile-linux-amd64.json"
		stageName = "batch-021-realized-stages-linux-amd64.json"
	}
	if dir := os.Getenv("MOLLU_PRECISION_RECEIPTS"); dir != "" {
		for _, path := range []string{profileName, stageName} {
			if _, err := os.Stat(filepath.Join(dir, path)); !os.IsNotExist(err) {
				t.Fatalf("refusing to replace %s in receipt directory", path)
			}
		}
		pipelineWriteJSON(t, filepath.Join(dir, profileName), profile)
		pipelineWriteJSON(t, filepath.Join(dir, stageName), receipt)
		return
	}
	var archived precisionProfileEnvelope
	pipelineReadJSON(t, filepath.Join("..", "..", "benchmarks", profileName), &archived)
	if err := validatePrecisionProfile(archived, profile); err != nil {
		t.Fatal(err)
	}
}
