package quantized

import (
	"encoding/json"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/dft"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/circuits/common/lintrans"
	commonpoly "github.com/tuneinsight/lattigo/v6/circuits/common/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	b285SpecSHA  = "bea0ad463c8629dbb2072846f13b6df3ba458b5f8435244a235bd3f45aa35291"
	b285ScoutSHA = "949d2f556be1d4b586478b54c9d76afc438f3bd19d36108b4cc42f9ac3519248"
	b285CasesSHA = "6ca5cb4044d2e6a7a83107d5348d029f4aced11b52855b5fdab7b053959e9d57"
)

func b285PublicCtS(t *testing.T, p ckks.Parameters, inputScale uint64, control map[int][]int64) (map[int][]int64, map[string]any, bool) {
	t.Helper()
	q0 := p.Q()[0]
	literal := dft.MatrixLiteral{
		Type: dft.HomomorphicEncode, Format: dft.RepackImagAsReal,
		LogSlots: 4, LevelQ: 14, LevelP: 0, Levels: []int{1},
		Scaling: big.NewFloat(float64(inputScale) / (18 * float64(q0))),
	}
	encoder := ckks.NewEncoder(p)
	ideal := literal.GenMatrices(p.LogN(), p.EncodingPrecision())
	matrix, err := dft.NewMatrixFromLiteral(p, literal, encoder)
	checkSignedCKKSError(t, err)
	if len(ideal) != 1 || len(matrix.Matrices) != 1 {
		t.Fatal("B285 expects one CtS factor")
	}
	mat := lintrans.LinearTransformation(matrix.Matrices[0])
	if len(mat.Vec) != 16 || !mat.Scale.Equal(rlwe.NewScale(p.Q()[14])) {
		t.Fatal("unexpected public CtS shape or scale")
	}
	diagonals := lintrans.Diagonals[*bignum.Complex](ideal[0])
	bsgs, _, _ := mat.BSGSIndex()
	pt := ckks.NewPlaintext(p, 0)
	*pt.MetaData = *mat.MetaData
	pt.IsMontgomery = false
	if pt.Slots() != 32 || !pt.IsNTT || !pt.IsBatched {
		t.Fatal("unexpected public CtS coefficient metadata")
	}
	scale := mat.Scale.Float64()
	r0 := p.RingQ().AtLevel(0)
	coeffs := make(map[int][]int64, len(mat.Vec))
	var maxError, maxIdeal float64
	var nonzero int
	var maxDifference, maxCoefficient int64
	roundtrip, aligned := make([]complex128, 32), make([]complex128, 32)
	for giant, babies := range bsgs {
		for _, baby := range babies {
			offset := giant + baby
			values, err := diagonals.At(offset, 32)
			checkSignedCKKSError(t, err)
			r0.IMForm(mat.Vec[offset].Q, pt.Value)
			checkSignedCKKSError(t, encoder.Decode(pt, roundtrip))
			utils.RotateSliceAllocFree(roundtrip, giant, aligned)
			for j, value := range values {
				z := value.Complex128()
				norm := cmplx.Abs(z) * scale
				distance := cmplx.Abs(z-aligned[j]) * scale
				if !finiteB277(norm) || !finiteB277(distance) || norm+1 >= .5*float64(q0) {
					t.Fatal("public CtS diagonal lost the centered coordinate bound")
				}
				maxIdeal, maxError = max(maxIdeal, norm), max(maxError, distance)
			}
			r0.INTT(pt.Value, pt.Value)
			signed := make([]int64, p.N())
			for i, w := range pt.Value.Coeffs[0] {
				if w >= q0 {
					t.Fatal("noncanonical Q0 word")
				}
				signed[i] = int64(w)
				if w > q0/2 {
					signed[i] -= int64(q0)
				}
				if signed[i] != 0 {
					nonzero++
				}
				maxCoefficient = max(maxCoefficient, signed[i], -signed[i])
				if control != nil {
					if len(control[offset]) != p.N() {
						t.Fatal("public CtS comparison lost a matching diagonal")
					}
					d := signed[i] - control[offset][i]
					maxDifference = max(maxDifference, d, -d)
				}
			}
			coeffs[offset] = signed
		}
	}
	if len(coeffs) != 16 {
		t.Fatal("incomplete public CtS comparison")
	}
	ok := nonzero != 0 && maxDifference <= 1
	return coeffs, map[string]any{
		"passes": ok, "q14": p.Q()[14], "factor_count": len(matrix.Matrices), "diagonals": len(coeffs),
		"q0_nonzero_coefficients": nonzero, "q0_max_abs_signed_coefficient": maxCoefficient,
		"max_signed_coefficient_difference_to_control": maxDifference,
		"max_scaled_ideal_slot_magnitude":              maxIdeal, "max_scaled_slot_roundtrip_error": maxError,
	}, ok
}

func b285Map(values []complex128, f func(complex128) complex128) []complex128 {
	result := make([]complex128, len(values))
	for i, value := range values {
		result[i] = f(value)
	}
	return result
}

func b285Cosine(cosine bignum.Polynomial, x complex128) complex128 {
	var b1, b2 complex128
	for i := len(cosine.Coeffs) - 1; i > 0; i-- {
		var c complex128
		if cosine.Coeffs[i] != nil {
			c = cosine.Coeffs[i].Complex128()
		}
		b1, b2 = 2*x*b1-b2+c, b1
	}
	return x*b1 - b2 + cosine.Coeffs[0].Complex128()
}

type b285StageRead func(string, *rlwe.Ciphertext, int, []complex128, []complex128) []complex128
type b285CosineEval func(commonpoly.PowerBasis, rlwe.Scale, []complex128, []complex128, b285StageRead) (*rlwe.Ciphertext, []complex128)

func b285Trace(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, dec *rlwe.Decryptor, stock *mod1.Evaluator,
	ct *rlwe.Ciphertext, inverse bignum.Polynomial, output uint64, inputs, targets []complex128, transparent bool) map[string]any {
	t.Helper()
	return b285TraceCosine(t, p, enc, dec, stock, ct, inverse, output, inputs, targets, transparent, 16, nil)
}

func b285TraceCosine(t *testing.T, p ckks.Parameters, enc *ckks.Encoder, dec *rlwe.Decryptor, stock *mod1.Evaluator,
	ct *rlwe.Ciphertext, inverse bignum.Polynomial, output uint64, inputs, targets []complex128, transparent bool,
	maxPower int, override b285CosineEval) map[string]any {
	t.Helper()
	const n = 20
	eval, poly, parameters := stock.Evaluator, stock.PolynomialEvaluator, stock.Parameters
	report := map[string]any{"status": "incomplete", "transparent": transparent}
	stages := map[string]any{}
	report["stages"] = stages
	stage := func(name string, c *rlwe.Ciphertext, level int, local, nominal []complex128) []complex128 {
		t.Helper()
		if c.Level() != level || c.Degree() != 1 || c.N() != p.N() || c.Slots() != 32 ||
			!c.IsNTT || !c.IsBatched || c.IsMontgomery || c.Scale.Value.Sign() <= 0 {
			t.Fatalf("%s unexpected ciphertext metadata", name)
		}
		if transparent {
			for _, limb := range c.Value[1].Coeffs {
				for _, word := range limb {
					if word != 0 {
						t.Fatalf("%s zero-mask invariant failed", name)
					}
				}
			}
		}
		values := b282Decode(t, enc, dec.DecryptNew(c))[:n]
		localError, nominalError := b282MaxError(values, local), b282MaxError(values, nominal)
		if !finiteB277(localError) || !finiteB277(nominalError) {
			t.Fatalf("%s nonfinite reference comparison", name)
		}
		stages[name] = map[string]any{"q_level": level, "scale_hex": c.Scale.Value.Text('x', -1),
			"values": b282Words(values), "local_error": localError, "nominal_error": nominalError}
		return values
	}
	in := stage("input", ct, 13, inputs, inputs)
	v := ct.CopyNew()
	v.Scale = parameters.ScalingFactor()
	cosine := parameters.Mod1Poly.Clone()
	offset := new(big.Float).Sub(&cosine.B, &cosine.A)
	offset.Mul(offset, new(big.Float).SetFloat64(parameters.IntervalShrinkFactor()))
	offset.Quo(big.NewFloat(-.5), offset)
	offset64, _ := offset.Float64()
	shift := func(x complex128) complex128 { return x + complex(offset64, 0) }
	checkSignedCKKSError(t, eval.Add(v, offset, v))
	nominal := b285Map(inputs, shift)
	actual := stage("shift", v, 13, b285Map(in, shift), nominal)
	targetScale := v.Scale
	for i := range parameters.DoubleAngle {
		qIndex := v.Level() - cosine.Depth() - parameters.DoubleAngle + i + 1
		targetScale = targetScale.Mul(rlwe.NewScale(p.Q()[qIndex]))
		targetScale.Value.Sqrt(&targetScale.Value)
	}
	powers := commonpoly.NewPowerBasis(v, cosine.Basis)
	checkSignedCKKSError(t, powers.GenPower(maxPower, false, eval))
	double := func(x complex128) complex128 { return 2*x*x - 1 }
	lastPower, nominalPower := actual, nominal
	for i, name := range []string{"T2", "T4", "T8", "T16"} {
		if 2<<i > maxPower {
			break
		}
		nominalPower = b285Map(nominalPower, double)
		lastPower = stage(name, powers.Value[2<<i], 12-i, b285Map(lastPower, double), nominalPower)
	}
	clearCosine := func(x complex128) complex128 { return b285Cosine(cosine, x) }
	var err error
	stockLocal := b285Map(actual, clearCosine)
	local := stockLocal
	if override == nil {
		v, err = poly.EvaluateFromPowerBasis(powers, cosine, rlwe.NewScale(targetScale))
		checkSignedCKKSError(t, err)
	} else {
		v, local = override(powers, targetScale, actual, nominal, stage)
	}
	nominal = b285Map(nominal, clearCosine)
	actual = stage("cosine", v, 8, local, nominal)
	if override != nil {
		report["cosine_error_against_stock_clear"] = b282MaxError(actual, stockLocal)
		exponents := make([]int, 0, len(powers.Value))
		for exponent := range powers.Value {
			exponents = append(exponents, exponent)
		}
		slices.Sort(exponents)
		report["shared_power_degrees"] = exponents
	}
	for i, name := range []string{"angle1", "angle2", "angle3"} {
		checkSignedCKKSError(t, eval.MulRelin(v, v, v))
		checkSignedCKKSError(t, eval.Add(v, v, v))
		checkSignedCKKSError(t, eval.Add(v, -1, v))
		checkSignedCKKSError(t, eval.Rescale(v, v))
		if i == 2 {
			v.Scale = ct.Scale
		}
		nominal = b285Map(nominal, double)
		actual = stage(name, v, 7-i, b285Map(actual, double), nominal)
	}
	if override == nil {
		stockOut, err := stock.EvaluateAndScaleNew(ct, 1)
		checkSignedCKKSError(t, err)
		report["stock_output_matches"] = v.Equal(stockOut)
		if !v.Equal(stockOut) {
			t.Fatal("scalar trace changed the actual stock EvalMod output")
		}
	}
	wantScale := rlwe.NewScale(output)
	final, err := poly.Evaluate(v, inverse, wantScale)
	checkSignedCKKSError(t, err)
	if !final.Scale.Equal(wantScale) {
		t.Fatal("incorrect terminal inverse scale")
	}
	clearInverse := func(x complex128) complex128 { return inverse.Evaluate(x).Complex128() }
	answer := stage("inverse", final, 1, b285Map(actual, clearInverse), b285Map(nominal, clearInverse))
	gate := b282MaxError(answer, targets)
	report["max_error_to_inverse_rms"], report["status"] = gate, "numerical_failure"
	if gate <= b282Gate {
		report["status"] = "passes_sampled_gate"
	}
	return report
}

func b285Scalar(t *testing.T, p ckks.Parameters, logF int, output uint64, points []b282FixturePoint,
	cosine, inverse bignum.Polynomial, measureFresh bool) map[string]any {
	t.Helper()
	inputs, targets := make([]complex128, 32), make([]complex128, len(points))
	for i, point := range points {
		inputs[i], targets[i] = complex(point.Input, 0), complex(point.Target, 0)
	}
	enc := ckks.NewEncoder(p)
	pt := ckks.NewPlaintext(p, 13)
	pt.LogDimensions.Cols = 5
	checkSignedCKKSError(t, enc.Encode(inputs, pt))
	transparent := ckks.NewCiphertext(p, 1, pt.Level())
	*transparent.MetaData = *pt.MetaData
	transparent.Value[0].Copy(pt.Value)
	g := rlwe.NewKeyGenerator(p)
	sk := g.GenSecretKeyNew()
	cap, pLevel := pt.Level(), 0
	key := g.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &cap, LevelP: &pLevel, Compressed: true})
	loaded := new(rlwe.RelinearizationKey)
	profile := b263Profile{Name: "b285_scalar", P: p.P()}
	keyReceipt := b263KeyFrame(t, p, profile, "relinearize_q13", 0, cap, 0, key, loaded, &key.EvaluationKey, &loaded.EvaluationKey)
	dec := rlwe.NewDecryptor(p, sk)
	eval := ckks.NewEvaluator(p, rlwe.NewMemEvaluationKeySet(loaded))
	poly := polynomial.NewEvaluator(p, eval)
	stock := mod1.NewEvaluator(eval, poly, mod1.Parameters{
		LevelQ: cap, LogDefaultScale: logF, K: 18, LogMessageRatio: 3, DoubleAngle: 3,
		QDiff: float64(p.Q()[0]) / (1 << 34), Sqrt2Pi: 1, Mod1Type: mod1.CosDiscrete, Mod1Poly: cosine,
	})
	result := map[string]any{"q": p.Q(), "p": p.P(), "input_scale": 1 << logF, "output_scale": output,
		"rlk": keyReceipt, "secret_distribution": p.Xs(), "error_distribution": p.Xe()}
	control := b285Trace(t, p, enc, dec, stock, transparent, inverse, output, inputs[:len(points)], targets, true)
	result["transparent"] = control
	if measureFresh && control["status"] == "passes_sampled_gate" {
		ct, err := rlwe.NewEncryptor(p, sk).EncryptNew(pt)
		checkSignedCKKSError(t, err)
		result["fresh"] = b285Trace(t, p, enc, dec, stock, ct, inverse, output, inputs[:len(points)], targets, false)
	}
	return result
}

func TestBatch285ScalarTrace(t *testing.T) {
	path := os.Getenv("MOLLU_B285_RECEIPT")
	if path == "" {
		t.Skip("requires the B285 scalar trace receipt path")
	}
	rev := os.Getenv("MOLLU_B285_SOURCE")
	if len(rev) != 40 || runtime.GOMAXPROCS(0) != 1 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/285-scalar-trace-spec.md") != b285SpecSHA {
		t.Fatal("B285 frozen source or process configuration changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b285-scalar-trace/v1", "source_revision": rev, "spec_sha256": b285SpecSHA,
		"b284_sha256": b285ScoutSHA, "b282_cases_sha256": b285CasesSHA, "go": runtime.Version(),
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "binary_sha256": complexPanelFileHash(t, binary),
		"gate": b282Gate, "status": "incomplete"}
	t.Cleanup(func() {
		jsonOutput := json.NewEncoder(file)
		jsonOutput.SetIndent("", "  ")
		checkSignedCKKSError(t, jsonOutput.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	control, _, cosine, inverse, sqrt2Pi := b282Scaffold(t)
	var scout struct {
		Q      []uint64 `json:"selected_q"`
		P      []uint64 `json:"p"`
		F      uint64   `json:"f"`
		Output uint64   `json:"output"`
	}
	b277Read(t, "../../benchmarks/batch-284-prime-scout.json", b285ScoutSHA, &scout)
	candidate, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: scout.Q, P: scout.P, LogDefaultScale: 24,
	})
	checkSignedCKKSError(t, err)
	if sqrt2Pi != 1 || scout.F != 1<<24 || scout.Output != 1<<33 ||
		candidate.Q()[0] != control.Q()[0] || candidate.Q()[1] != control.Q()[1] || candidate.P()[0] != control.P()[0] {
		t.Fatal("B285 public parameters changed")
	}
	var archived struct {
		Points []b282FixturePoint `json:"points"`
	}
	b277Read(t, "../../benchmarks/batch-282-fresh-scalar-raw.json", b285CasesSHA, &archived)
	if len(archived.Points) != 20 {
		t.Fatal("unexpected chart roster")
	}
	controlCoeffs, ctrlPublic, ok := b285PublicCtS(t, control, 1<<20, nil)
	report["control_public_cts"] = ctrlPublic
	if !ok {
		t.Fatal("B282 control public CtS did not qualify")
	}
	_, candPublic, ok := b285PublicCtS(t, candidate, scout.F, controlCoeffs)
	report["candidate_public_cts"] = candPublic
	if !ok {
		report["status"] = "public_cts_failure"
		return
	}
	report["control"] = b285Scalar(t, control, 20, 1<<20, archived.Points, cosine, inverse, false)
	result := b285Scalar(t, candidate, 24, scout.Output, archived.Points, cosine, inverse, true)
	report["candidate"] = result
	report["status"] = result["transparent"].(map[string]any)["status"]
	if fresh, exists := result["fresh"]; exists {
		report["status"] = fresh.(map[string]any)["status"]
	}
	t.Logf("B285 candidate status %v", report["status"])
}
