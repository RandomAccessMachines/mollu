package quantized

import (
	"encoding/json"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"path/filepath"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
)

const rmsRetagLogScale = 28
const rmsRetagLogEval = 43
const rmsRetagRatio = 256

func rmsRetagParameters(logN, logSlots int) (bootstrapping.Parameters, error) {
	residual, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, Q: rmsRefreshResidual, P: []uint64{rmsRefreshP0}, LogDefaultScale: 34,
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	cfg, err := bootstrapping.NewParametersFromLiteral(residual, bootstrapping.ParametersLiteral{
		LogN: utils.Pointy(logN), LogSlots: utils.Pointy(logSlots), LogP: []int{52},
		Xs: residual.Xs(), Xe: residual.Xe(),
		CoeffsToSlotsFactorizationDepthAndLogScales: [][]int{{42}, {42}, {42}},
		SlotsToCoeffsFactorizationDepthAndLogScales: [][]int{{35}, {35}, {35}},
		EvalModLogScale: utils.Pointy(rmsRetagLogEval), K: utils.Pointy(rmsRefreshK),
		Mod1Degree: utils.Pointy(rmsRefreshDegree), DoubleAngle: utils.Pointy(2),
		Mod1InvDegree: utils.Pointy(0), EphemeralSecretWeight: utils.Pointy(32),
		LogMessageRatio: utils.Pointy(8), Mod1Type: mod1.CosDiscrete,
	})
	if err != nil {
		return bootstrapping.Parameters{}, err
	}
	cfg.BootstrappingParameters, err = ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, Q: cfg.BootstrappingParameters.Q(), P: []uint64{rmsRefreshP0},
		LogDefaultScale: 34, Xs: residual.Xs(), Xe: residual.Xe(),
	})
	cfg.SlotsToCoeffsParameters.Scaling = new(big.Float).SetFloat64(1.0 / 64)
	return cfg, err
}

func rmsRetagScreen(t *testing.T, p ckks.Parameters, m mod1.Parameters, fit []complex128) map[string]any {
	t.Helper()
	phase, err := rmsRefreshClearPhase(p, fit)
	checkSignedCKKSError(t, err)
	enc := ckks.NewEncoder(p)
	pt := ckks.NewPlaintext(p, 0)
	checkSignedCKKSError(t, enc.Encode(fit, pt))
	encoded := make([]complex128, len(fit))
	checkSignedCKKSError(t, enc.Decode(pt, encoded))
	var codecError float64
	for i, v := range encoded {
		codecError = max(codecError, cmplx.Abs(v-fit[i]))
	}
	inputAllowance := 5e-4
	perturb := (inputAllowance + codecError) * float64(uint64(1<<34)) / float64(rmsRefreshQ0)
	cos, exact := rmsRefreshCoefficients(m.Mod1Poly)
	identity := []float64{0, 1}
	var peak, clean, perturbed, rawRadius, square float64
	for _, x := range phase {
		rawRadius, square = max(rawRadius, math.Abs(x)), square+x*x
		var localClean, localPerturbed float64
		for carry := -17; carry <= 17; carry++ {
			for _, delta := range []float64{-perturb, 0, perturb} {
				y := rmsRefreshPolyValue(float64(carry)+x+delta, m, cos, identity)
				e := math.Abs(y - m.QDiff*(x+delta))
				if !storiesFinite(e) {
					t.Fatalf("nonfinite polynomial at carry %d", carry)
				}
				if delta == 0 {
					localClean = max(localClean, e)
				}
				localPerturbed = max(localPerturbed, e)
			}
		}
		peak = max(peak, localPerturbed)
		clean, perturbed = clean+localClean, perturbed+localPerturbed
	}
	conditionalRadius := rawRadius + perturb
	sineSlotBound := (2 * math.Pi) * (2 * math.Pi) / 6 *
		conditionalRadius * math.Pow(math.Sqrt(square)+perturb, 2) * m.QDiff * 4
	return map[string]any{
		"encoded_coefficient_radius": rawRadius, "encoded_coefficient_squared_norm": square,
		"public_codec_max_slot_error": codecError, "conditional_incoming_slot_error": inputAllowance,
		"conditional_normalized_coefficient_error": perturb, "conditional_principal_radius": conditionalRadius,
		"ideal_sine_conditional_slot_error_estimate": sineSlotBound, "max_scalar_error": peak,
		"clean_summed_slot_error_estimate": 4 * clean, "endpoint_summed_slot_error_estimate": 4 * perturbed,
		"passes":           conditionalRadius < 1.0/rmsRetagRatio && 4*perturbed <= 5e-4,
		"cos_exact_dyadic": exact,
	}
}

func TestBatch175RMSRetagScreen(t *testing.T) {
	input, receipt := os.Getenv("MOLLU_B175_FIXTURE"), os.Getenv("MOLLU_B175_RECEIPT")
	if input == "" && receipt == "" {
		t.Skip("requires the pinned RMS fixture and a fresh B175 receipt")
	}
	if input == "" || receipt == "" || runtime.GOMAXPROCS(0) != 2 {
		t.Fatal("incomplete B175 experiment configuration")
	}
	var fixture successorFixture
	fixtureHash := oddGapLoad(t, input, &fixture)
	if fixtureHash != successorSHA || len(fixture.Pairs) != terminalAttentionLanes {
		t.Fatal("detached B175 fixture")
	}
	cfg, err := rmsRetagParameters(14, 13)
	checkSignedCKKSError(t, err)
	m, err := mod1.NewParametersFromLiteral(cfg.BootstrappingParameters, cfg.Mod1ParametersLiteral)
	checkSignedCKKSError(t, err)
	if m.Mod1InvPoly != nil || m.DoubleAngle != 2 || m.MessageRatio() != rmsRetagRatio {
		t.Fatal("changed inverse-free polynomial profile")
	}
	p := cfg.ResidualParameters
	warm, _ := rmsRefreshVectors([]successorRow{fixture.Warmup}, p.MaxSlots())
	packet, _ := rmsRefreshVectors(fixture.Pairs, p.MaxSlots())
	sw, sp := rmsRetagScreen(t, p, m, warm), rmsRetagScreen(t, p, m, packet)
	enc := ckks.NewEncoder(p)
	pt := ckks.NewPlaintext(p, 0)
	checkSignedCKKSError(t, enc.Encode(packet, pt))
	secret := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	ct, err := rlwe.NewEncryptor(p, secret).EncryptNew(pt)
	checkSignedCKKSError(t, err)
	retag := ct.CopyNew()
	retag.Scale = rlwe.NewScale(uint64(1 << rmsRetagLogScale))
	if retag.Level() != 0 || !retag.Value[0].Equal(&ct.Value[0]) || !retag.Value[1].Equal(&ct.Value[1]) {
		t.Fatal("scale retag changed actual coefficient residues")
	}
	old, new := make([]complex128, p.MaxSlots()), make([]complex128, p.MaxSlots())
	dec := rlwe.NewDecryptor(p, secret)
	checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(ct), old))
	checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(retag), new))
	var tagError float64
	for i := range new {
		e := cmplx.Abs(new[i] - 64*old[i])
		if !storiesFinite(e) {
			t.Fatal("nonfinite retag witness")
		}
		tagError = max(tagError, e)
	}
	measurePrices := []map[string]any{rmsRefreshPrice(cfg, rmsRefreshCaps(cfg))}
	for _, logSlots := range []int{13, 14} {
		n15, err := rmsRetagParameters(15, logSlots)
		checkSignedCKKSError(t, err)
		measurePrices = append(measurePrices, rmsRefreshPrice(n15, rmsRefreshCaps(n15)))
	}
	passed := sw["passes"].(bool) && sp["passes"].(bool) && tagError <= 2e-12 &&
		measurePrices[0]["coefficient_key_bytes"].(int64) < 5548015616
	exe, err := os.Executable()
	checkSignedCKKSError(t, err)
	r := map[string]any{"schema": "mollu/batch-175/rms-retag-screen/v1", "passed": passed,
		"scope": "finite public coefficient and scale-tag screen, without native refresh",
		"go":    runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "argv": os.Args,
		"fixture_sha256": fixtureHash, "source_sha256": complexPanelSourceHashes(t), "binary_sha256": complexPanelFileHash(t, exe),
		"protocol_sha256": complexPanelFileHash(t, filepath.Join("..", "..", "research", "batches", "175-retag-rms-screen.md")),
		"retag_log_scale": rmsRetagLogScale, "log_evalmod_scale": rmsRetagLogEval, "log_message_ratio": 8, "integer_scale_down": 1,
		"integer_mod_up_scale": 128, "cts_public_factor": 1, "stc_public_factor": 1.0 / 64, "qdiff": m.QDiff, "sqrt_two_pi": m.Sqrt2Pi,
		"retag_ciphertext_coefficients_equal": true, "retag_decode_max_error_against_64x": tagError,
		"warmup": sw, "packet": sp, "modeled_prices": measurePrices}
	out, err := os.OpenFile(receipt, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(out)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(r))
	checkSignedCKKSError(t, out.Close())
	t.Logf("passes %v; warmup radius %.10g / sum %.10g; packet radius %.10g / sum %.10g; key coefficient bytes %d",
		passed, sw["conditional_principal_radius"], sw["endpoint_summed_slot_error_estimate"],
		sp["conditional_principal_radius"], sp["endpoint_summed_slot_error_estimate"], measurePrices[0]["coefficient_key_bytes"])
}
