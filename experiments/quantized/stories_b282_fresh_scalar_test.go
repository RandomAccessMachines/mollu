package quantized

import (
	"encoding/json"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/mod1"
	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	b282SpecSHA = "ae95c05d3410d09951d17ba6a6417772882d14b3d6ced3a61e6dfc6d2b05032c"
	b282HighSHA = "4014455887ac556c45d84896152f5b1bad72bbdc42b112dc80552ef5c796ad70"
	b282Q       = 13
	b282LogF    = 20
	b282Gate    = 5e-4
)

type b282FixturePoint struct {
	Carry  int     `json:"carry"`
	Energy float64 `json:"energy"`
	Input  float64 `json:"input"`
	Target float64 `json:"target"`
}

func b282Scaffold(t *testing.T) (ckks.Parameters, *big.Rat, bignum.Polynomial, bignum.Polynomial, float64) {
	t.Helper()
	var high struct {
		Geometry struct {
			Q         []uint64 `json:"high_q"`
			P         []uint64 `json:"high_p"`
			Amplitude string   `json:"strict_chart_amplitude"`
		} `json:"geometry_and_prices"`
	}
	var stock struct {
		Profiles []struct {
			K    float64  `json:"k"`
			Sqrt float64  `json:"sqrt_2pi"`
			Cos  []string `json:"cos_exact_dyadic"`
		} `json:"profiles"`
	}
	var fused struct {
		Fits []struct {
			Degree int      `json:"degree"`
			Coeffs []string `json:"quantized_monomial_numerators_in_2^-40"`
		} `json:"fits"`
	}
	b277Read(t, "../../benchmarks/batch-281-wide-energy-replay.json", b282HighSHA, &high)
	b277Read(t, "../../benchmarks/batch-268-stock-refresh-screen-raw.json",
		"80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab", &stock)
	b277Read(t, "../../benchmarks/batch-272-fused-inverse.json",
		"62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955", &fused)
	q, p := high.Geometry.Q, high.Geometry.P
	if len(q) != 15 || q[0] != 17179672577 || q[14] != 562949952798721 || len(p) != 1 || p[0] != b249P {
		t.Fatal("B282 high basis changed")
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: q, P: p, LogDefaultScale: b282LogF,
	})
	checkSignedCKKSError(t, err)
	h, ok := new(big.Rat).SetString(high.Geometry.Amplitude)
	d := new(big.Rat).SetFrac(new(big.Int).Mul(new(big.Int).Lsh(big.NewInt(1), 51), big.NewInt(741451)), big.NewInt(b271Q2))
	want := new(big.Rat).Mul(d, d)
	want.Mul(want, big.NewRat(14<<19, 1))
	want.Quo(want, big.NewRat(int64(q[1]), 1))
	want.Quo(want, big.NewRat(int64(q[0]), 1))
	if !ok || h.Cmp(want) != 0 {
		t.Fatal("B282 physical chart amplitude differs from its exact phase equation")
	}
	profile := stock.Profiles[47]
	if profile.K != 18 || profile.Sqrt != 1 || len(profile.Cos) != 64 {
		t.Fatal("B282 archived cosine profile changed")
	}
	for _, fit := range fused.Fits {
		if fit.Degree == 15 && len(fit.Coeffs) == 16 {
			return params, h, b277Polynomial(t, profile.Cos[:29], true), b277Polynomial(t, fit.Coeffs, false), profile.Sqrt
		}
	}
	t.Fatal("B282 degree-15 fit is unavailable")
	return ckks.Parameters{}, nil, bignum.Polynomial{}, bignum.Polynomial{}, 0
}

func b282Words(words []complex128) [][2]float64 {
	encoded := make([][2]float64, len(words))
	for i, v := range words {
		encoded[i] = [2]float64{real(v), imag(v)}
	}
	return encoded
}

func b282ClearSine(p bignum.Polynomial, x complex128) complex128 {
	// Input is already divided by K; stock mod1 subtracts 1/(4K).
	x -= 1.0 / 72
	var b1, b2 complex128
	for i := len(p.Coeffs) - 1; i > 0; i-- {
		var c complex128
		if p.Coeffs[i] != nil {
			c = p.Coeffs[i].Complex128()
		}
		b1, b2 = 2*x*b1-b2+c, b1
	}
	v := x*b1 - b2 + p.Coeffs[0].Complex128()
	for range 3 {
		v = 2*v*v - 1
	}
	return v
}

func b282MaxError(got, want []complex128) float64 {
	peak := 0.0
	for i, value := range got {
		peak = max(peak, cmplx.Abs(value-want[i]))
	}
	return peak
}

func b282Decode(t *testing.T, codec *ckks.Encoder, pt *rlwe.Plaintext) []complex128 {
	t.Helper()
	v := make([]complex128, pt.Slots())
	checkSignedCKKSError(t, codec.Decode(pt, v))
	for _, x := range v {
		if !finiteB277(real(x)) || !finiteB277(imag(x)) {
			t.Fatal("B282 encountered nonfinite decoded coordinates")
		}
	}
	return v
}

func b282Stages(t *testing.T, params ckks.Parameters, codec *ckks.Encoder, dec *rlwe.Decryptor, nativeSine *mod1.Evaluator,
	poly *polynomial.Evaluator, ct *rlwe.Ciphertext, cosine, inverse bignum.Polynomial, points []b282FixturePoint,
	inputs, idealSine, targets []complex128, report map[string]any) {
	t.Helper()
	report["status"] = "incomplete"
	f := params.NewScale(uint64(1) << b282LogF)
	clearSine := make([]complex128, len(points))
	clearFinal := make([]complex128, len(points))
	for i, z := range inputs {
		clearSine[i] = b282ClearSine(cosine, z)
		clearFinal[i] = inverse.Evaluate(clearSine[i]).Complex128()
	}
	report["clear_sine_from_decoded_input"] = b282Words(clearSine)
	report["clear_inverse_from_decoded_input"] = b282Words(clearFinal)
	report["max_clear_phase_to_inverse_error"] = b282MaxError(clearFinal, targets)
	stage := func(name string, result *rlwe.Ciphertext, level int) ([]complex128, bool) {
		report[name+"_q"] = result.Level()
		report[name+"_scale_hex"] = result.Scale.Value.Text('x', -1)
		report[name+"_scale_exact"] = result.Scale.Equal(f)
		if result.Level() != level || result.Degree() != 1 || result.N() != params.N() || result.Slots() != 32 ||
			!result.IsNTT || !result.IsBatched || result.IsMontgomery {
			report["status"] = name + "_metadata_failure"
			return nil, false
		}
		values := b282Decode(t, codec, dec.DecryptNew(result))[:len(points)]
		report[name] = b282Words(values)
		return values, true
	}
	wave, err := nativeSine.EvaluateAndScaleNew(ct, 1)
	if err != nil {
		report["status"], report["api_error"] = "sine_api_failure", err.Error()
		return
	}
	sine, ok := stage("sine", wave, 5)
	if !ok {
		return
	}
	report["max_sine_including_input_error"] = b282MaxError(sine, idealSine)
	report["max_sine_arithmetic_error"] = b282MaxError(sine, clearSine)
	idealFromSine := make([]complex128, len(points))
	diagnosticHex := make([][2]string, len(points))
	outsideBinary64 := 0
	for i, v := range sine {
		ideal := inverse.Evaluate(v)
		diagnosticHex[i] = [2]string{ideal[0].Text('x', -1), ideal[1].Text('x', -1)}
		idealFromSine[i] = ideal.Complex128()
		if !finiteB277(real(idealFromSine[i])) || !finiteB277(imag(idealFromSine[i])) {
			outsideBinary64++
		}
	}
	if outsideBinary64 == 0 {
		report["ideal_inverse_from_native_sine"] = b282Words(idealFromSine)
	} else {
		report["ideal_inverse_diagnostic_outside_binary64"] = outsideBinary64
		report["ideal_inverse_from_native_sine_bigfloat_hex"] = diagnosticHex
	}
	result, err := poly.Evaluate(wave, inverse, f)
	if err != nil {
		report["status"], report["api_error"] = "f40_api_failure", err.Error()
		return
	}
	final, ok := stage("inverse", result, 1)
	if !ok {
		return
	}
	if outsideBinary64 == 0 {
		report["max_inverse_arithmetic_error"] = b282MaxError(final, idealFromSine)
	}
	error := b282MaxError(final, targets)
	report["max_inverse_total_error"] = error
	if !wave.Scale.Equal(f) || !result.Scale.Equal(f) {
		report["status"] = "scale_metadata_failure"
	} else if error > b282Gate {
		report["status"] = "numerical_failure"
	} else {
		report["status"] = "passes_sampled_gate"
	}
}

func TestBatch282FreshScalar(t *testing.T) {
	path := os.Getenv("MOLLU_B282_RECEIPT")
	if path == "" {
		t.Skip("requires B282 fresh scalar receipt path")
	}
	revision := os.Getenv("MOLLU_B282_SOURCE")
	if len(revision) != 40 || runtime.GOMAXPROCS(0) != 1 ||
		os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" ||
		complexPanelFileHash(t, "../../research/batches/282-fresh-scalar-spec.md") != b282SpecSHA {
		t.Fatal("B282 frozen source or process conditions changed")
	}
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0644)
	checkSignedCKKSError(t, err)
	bin, err := os.Executable()
	checkSignedCKKSError(t, err)
	report := map[string]any{"schema": "mollu/b282/fresh-scalar/v1", "source_revision": revision,
		"spec_sha256": b282SpecSHA, "high_geometry_sha256": b282HighSHA, "go_version": runtime.Version(),
		"platform": runtime.GOOS + "/" + runtime.GOARCH, "binary_sha256": complexPanelFileHash(t, bin), "status": "incomplete"}
	t.Cleanup(func() {
		enc := json.NewEncoder(file)
		enc.SetIndent("", "  ")
		checkSignedCKKSError(t, enc.Encode(report))
		checkSignedCKKSError(t, file.Close())
	})
	params, h, cosine, inverse, sqrt := b282Scaffold(t)
	report["q"], report["p"], report["chart_amplitude"] = params.Q(), params.P(), h.RatString()
	report["gate"], report["input_scale"], report["input_level"], report["slots"] = b282Gate, 1<<b282LogF, b282Q, 32
	report["secret_distribution"], report["error_distribution"] = params.Xs(), params.Xe()
	if params.Xs() != rlwe.DefaultXs || params.Xe() != rlwe.DefaultXe {
		t.Fatal("B282 sampler law changed")
	}

	var points []b282FixturePoint
	var targets, idealSine []complex128
	a, _ := h.Float64()
	inputs := make([]complex128, 32)
	for _, carry := range []int{-16, -3, 0, 3, 16} {
		for _, e := range []float64{-1, -249.0 / 256, 0, 1} {
			x := new(big.Rat).Mul(h, new(big.Rat).SetFloat64(e))
			x.Add(x, big.NewRat(int64(carry), 1))
			x.Quo(x, big.NewRat(18, 1))
			v, _ := x.Float64()
			inputs[len(points)] = complex(v, 0)
			want := 8 / math.Sqrt(9+7*e)
			points = append(points, b282FixturePoint{Carry: carry, Energy: e, Input: v, Target: want})
			targets = append(targets, complex(want, 0))
			idealSine = append(idealSine, complex(math.Sin(2*math.Pi*a*e), 0))
		}
	}
	report["points"] = points
	codec := ckks.NewEncoder(params)
	input := ckks.NewPlaintext(params, b282Q)
	input.LogDimensions.Cols = 5
	checkSignedCKKSError(t, codec.Encode(inputs, input))
	encoded := b282Decode(t, codec, input)[:len(points)]
	report["encoded_plaintext"] = b282Words(encoded)
	report["max_input_rounding_error"] = b282MaxError(encoded, inputs)

	generator := rlwe.NewKeyGenerator(params)
	sk := generator.GenSecretKeyNew()
	cap, aux := b282Q, 0
	key := generator.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &cap, LevelP: &aux, Compressed: true})
	loaded := new(rlwe.RelinearizationKey)
	profile := b263Profile{Name: "b282_one_p", P: params.P()}
	report["relinearization_key"] = b263KeyFrame(t, params, profile, "relinearize_q13", 0, cap, 0, key, loaded, &key.EvaluationKey, &loaded.EvaluationKey)
	dec := rlwe.NewDecryptor(params, sk)
	ct, err := rlwe.NewEncryptor(params, sk).EncryptNew(input)
	checkSignedCKKSError(t, err)
	fresh := b282Decode(t, codec, dec.DecryptNew(ct))[:len(points)]
	report["fresh_input"] = b282Words(fresh)
	report["max_fresh_encryption_error"] = b282MaxError(fresh, encoded)
	eval := ckks.NewEvaluator(params, rlwe.NewMemEvaluationKeySet(loaded))
	poly := polynomial.NewEvaluator(params, eval)
	sine := mod1.NewEvaluator(eval, poly, mod1.Parameters{
		LevelQ: cap, LogDefaultScale: b282LogF, K: 18, LogMessageRatio: 3, DoubleAngle: 3,
		QDiff:   float64(params.Q()[0]) / math.Exp2(math.Round(math.Log2(float64(params.Q()[0])))),
		Sqrt2Pi: sqrt, Mod1Type: mod1.CosDiscrete, Mod1Poly: cosine,
	})
	body := map[string]any{}
	b282Stages(t, params, codec, dec, sine, poly, ct, cosine, inverse, points, fresh, idealSine, targets, body)
	report["fresh"], report["status"] = body, body["status"]
	if body["status"] == "numerical_failure" {
		transparent := ckks.NewCiphertext(params, 1, cap)
		*transparent.MetaData = *input.MetaData
		transparent.Value[0].Copy(input.Value)
		control := map[string]any{}
		b282Stages(t, params, codec, dec, sine, poly, transparent, cosine, inverse, points, encoded, idealSine, targets, control)
		report["transparent_control"] = control
	}
	t.Logf("B282 status %v, fresh result error %v", report["status"], body["max_inverse_total_error"])
}
