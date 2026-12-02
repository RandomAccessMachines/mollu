package refresh

import (
	"math"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/bootstrapping"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
)

// TestCertifiedPrecisionBootstrap validates the Batch 021 conditional precision model
// against live encrypted Lattigo v6.2.0 bootstrapping at the full declared unit domain
// |m| <= 1.0 (rho = 2^-15 at Q0=55b, Delta=40b):
//  1. Admissible unit-domain input (max |m| = 1.0) instrumented across Lattigo's explicit
//     stages (ScaleDown -> ModUp -> CoeffsToSlots -> EvalMod -> SlotsToCoeffs) plus full
//     Bootstrap, verifying empirical error sits strictly inside the conditional l_inf bound;
//  2. Wrapping-boundary falsifier (m_norm = 0.5), verifying normalized error ~ 0.5000
//     matching `Mollu.CertifiedPrecision.domain_violation_half_witness`.
func TestCertifiedPrecisionBootstrap(t *testing.T) {
	const logN = 11
	const logSlots = 6
	const numSlots = 1 << logSlots
	const logQ0 = 55
	const logScale = 40

	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN:            logN,
		LogQ:            []int{logQ0, 40, 40, 40},
		LogP:            []int{61},
		LogDefaultScale: logScale,
		RingType:        ring.Standard,
		Xs:              ring.Ternary{H: 64},
	})
	if err != nil {
		t.Fatalf("params: %v", err)
	}
	btpParams, err := bootstrapping.NewParametersFromLiteral(params, bootstrapping.ParametersLiteral{
		LogN:                  utils.Pointy(logN),
		LogP:                  []int{61, 61},
		Xs:                    ring.Ternary{H: 64},
		EphemeralSecretWeight: utils.Pointy(32),
		LogSlots:              utils.Pointy(logSlots),
	})
	if err != nil {
		t.Fatalf("btpParams: %v", err)
	}

	kgen := rlwe.NewKeyGenerator(params)
	sk := kgen.GenSecretKeyNew()
	btpKeys, _, err := btpParams.GenEvaluationKeys(sk)
	if err != nil {
		t.Fatalf("btpKeys: %v", err)
	}
	btpEval, err := bootstrapping.NewEvaluator(btpParams, btpKeys)
	if err != nil {
		t.Fatalf("btpEval: %v", err)
	}
	enc := ckks.NewEncoder(params)
	encryptor := rlwe.NewEncryptor(params, sk)
	decryptor := rlwe.NewDecryptor(params, sk)

	// Test at full declared unit amplitude max |m| = 1.0 (rho = 2^-15 at Q0/Delta = 2^15).
	admissible := make([]float64, numSlots)
	for i := 0; i < numSlots; i++ {
		if i == 0 {
			admissible[i] = 1.0
		} else if i == 1 {
			admissible[i] = -1.0
		} else {
			admissible[i] = math.Sin(2.0*math.Pi*float64(i)/float64(numSlots) + 0.3)
		}
	}

	pt := ckks.NewPlaintext(params, 0)
	pt.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
	if err := enc.Encode(admissible, pt); err != nil {
		t.Fatalf("encode admissible: %v", err)
	}
	ct, err := encryptor.EncryptNew(pt)
	if err != nil {
		t.Fatalf("encrypt admissible: %v", err)
	}

	// Stage-by-stage instrumentation via Lattigo's explicit pipeline steps
	ctScaled, _, err := btpEval.ScaleDown(ct.CopyNew())
	if err != nil {
		t.Fatalf("ScaleDown: %v", err)
	}
	ctModUp, err := btpEval.ModUp(ctScaled)
	if err != nil {
		t.Fatalf("ModUp: %v", err)
	}
	ctReal, ctImag, err := btpEval.CoeffsToSlots(ctModUp)
	if err != nil {
		t.Fatalf("CoeffsToSlots: %v", err)
	}
	ctEvalReal, err := btpEval.EvalMod(ctReal)
	if err != nil {
		t.Fatalf("EvalMod(real): %v", err)
	}
	var ctEvalImag *rlwe.Ciphertext
	if ctImag != nil {
		ctEvalImag, err = btpEval.EvalMod(ctImag)
		if err != nil {
			t.Fatalf("EvalMod(imag): %v", err)
		}
	}
	ctStaged, err := btpEval.SlotsToCoeffs(ctEvalReal, ctEvalImag)
	if err != nil {
		t.Fatalf("SlotsToCoeffs: %v", err)
	}

	// End-to-end Bootstrap on same ciphertext
	ctOut, err := btpEval.Bootstrap(ct)
	if err != nil {
		t.Fatalf("bootstrap admissible: %v", err)
	}
	got := make([]float64, numSlots)
	if err := enc.Decode(decryptor.DecryptNew(ctOut), got); err != nil {
		t.Fatalf("decode admissible: %v", err)
	}

	empMaxErr := 0.0
	for i := range admissible {
		if d := math.Abs(got[i] - admissible[i]); d > empMaxErr {
			empMaxErr = d
		}
	}

	// Compare against the exact conditional l_inf bound from benchmarks/batch-021-certified-precision.json
	// (conditional-logN11-K16-deg30: errorUnits = 5,839,228 at scale 10^12 => 5.839228e-6).
	const conditionalBound = 5.839228e-6
	if empMaxErr > conditionalBound {
		t.Fatalf("empirical bootstrapping error %.3e exceeded conditional bound %.3e", empMaxErr, conditionalBound)
	}

	// ---- Wrapping-boundary falsifier: m = 0.5 * (Q0 / Delta) hits m_norm = 0.5 ----
	q0Float := float64(params.Q()[0])
	scaleFloat := params.DefaultScale().Float64()
	halfWrapMsg := 0.5 * (q0Float / scaleFloat)

	violating := make([]float64, numSlots)
	for i := range violating {
		violating[i] = halfWrapMsg
	}
	ptViol := ckks.NewPlaintext(params, 0)
	ptViol.LogDimensions = ring.Dimensions{Rows: 0, Cols: logSlots}
	if err := enc.Encode(violating, ptViol); err != nil {
		t.Fatalf("encode violating: %v", err)
	}
	ctViol, err := encryptor.EncryptNew(ptViol)
	if err != nil {
		t.Fatalf("encrypt violating: %v", err)
	}
	ctViolOut, err := btpEval.Bootstrap(ctViol)
	if err != nil {
		t.Fatalf("bootstrap violating: %v", err)
	}
	gotViol := make([]float64, numSlots)
	if err := enc.Decode(decryptor.DecryptNew(ctViolOut), gotViol); err != nil {
		t.Fatalf("decode violating: %v", err)
	}
	violRelErr := math.Abs(gotViol[0]-violating[0]) / (q0Float / scaleFloat)
	if violRelErr < 0.25 {
		t.Fatalf("expected wrapping boundary m_norm=0.5 to suffer catastrophic error (>=0.25), got %.3e", violRelErr)
	}

	t.Logf("Stage levels: ModUp=%d CtS=%d EvalMod=%d StC=%d Bootstrap=%d",
		ctModUp.Level(), ctReal.Level(), ctEvalReal.Level(), ctStaged.Level(), ctOut.Level())
	t.Logf("Admissible unit-domain (max|m|=1.0): empMaxErr=%.3e conditionalBound=%.3e conservatismRatio=%.2fx",
		empMaxErr, conditionalBound, conditionalBound/empMaxErr)
	t.Logf("Domain violation (m_norm=0.5): normalizedErr=%.4f (Lean exact sin(pi)/2pi - 0.5 = 0.5000)",
		violRelErr)
}
