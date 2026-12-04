package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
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

func b277Read(t *testing.T, path, hash string, target any) {
	t.Helper()
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	if fmt.Sprintf("%x", sha256.Sum256(data)) != hash {
		t.Fatalf("source hash differs for %s", path)
	}
	if err := json.Unmarshal(data, target); err != nil {
		t.Fatal(err)
	}
}

func b277Polynomial(t *testing.T, coefficients []string, cos bool) bignum.Polynomial {
	t.Helper()
	result := make([]*bignum.Complex, len(coefficients))
	for i, text := range coefficients {
		value, ok := new(big.Rat).SetString(text)
		if !ok {
			t.Fatalf("invalid rational coefficient %d: %s", i, text)
		}
		if cos && i%2 != 0 {
			if value.Sign() != 0 {
				t.Fatalf("nonzero odd coefficient %d", i)
			}
			continue
		}
		if !cos {
			value.Quo(value, big.NewRat(1<<40, 1))
		}
		coefficient := bignum.NewComplex()
		coefficient[0].SetPrec(384).SetRat(value)
		represented, _ := coefficient[0].Rat(nil)
		if represented.Cmp(value) != 0 {
			t.Fatalf("inexact coefficient conversion %d", i)
		}
		result[i] = coefficient
	}

	if cos {
		p := bignum.NewPolynomial(bignum.Chebyshev, result, [2]float64{-2.25, 2.25})
		p.IsOdd = false
		return p
	}
	return bignum.NewPolynomial(bignum.Monomial, result, nil)
}

func TestB277CompactScalar(t *testing.T) {
	output := os.Getenv("MOLLU_B277_RESULT")
	if output == "" {
		t.Skip("set MOLLU_B277_RESULT to run the fresh scalar isolation")
	}
	const stockHash = "80c851458a8bda7c430a3d12bb030c4afaf9f88d0cf1cafc567f6790531114ab"
	const fusedHash = "62e9d66617d6e736b5a1b37cb0735c10ccbf9b557b4f24890cd20a64bfd8e955"
	var stock struct {
		Profiles []struct {
			K    float64  `json:"k"`
			Sqrt float64  `json:"sqrt_2pi"`
			Diff float64  `json:"qdiff"`
			Cos  []string `json:"cos_exact_dyadic"`
		} `json:"profiles"`
	}
	var fused struct {
		Selected int `json:"selected_degree"`
		Fits     []struct {
			Degree int      `json:"degree"`
			Coeffs []string `json:"quantized_monomial_numerators_in_2^-40"`
		} `json:"fits"`
	}
	b277Read(t, "../../benchmarks/batch-268-stock-refresh-screen-raw.json", stockHash, &stock)
	b277Read(t, "../../benchmarks/batch-272-fused-inverse.json", fusedHash, &fused)
	if len(stock.Profiles) <= 47 || len(stock.Profiles[47].Cos) != 64 || fused.Selected != 15 {
		t.Fatal("frozen coefficient shape changed")
	}
	cos := stock.Profiles[47]
	var coef []string
	for _, fit := range fused.Fits {
		if fit.Degree == fused.Selected {
			coef = fit.Coeffs
		}
	}
	if len(coef) != 16 {
		t.Fatal("frozen inverse coefficients missing")
	}

	q := []uint64{36028797017456641, 9007199253921793, 65537, 163841, 557057, 786433, 1146881, 1179649, 1376257, 1769473, 2424833, 2654209, 2752513, 3604481, 3735553, 4423681}
	p := []uint64{522450862081}
	const inputLevel = 14
	const logScale = 23
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 14, Q: q, P: p, LogDefaultScale: logScale,
	})
	if err != nil {
		t.Fatal(err)
	}

	qp := new(big.Int).SetUint64(p[0])
	for _, prime := range q {
		qp.Mul(qp, new(big.Int).SetUint64(prime))
	}
	type point struct {
		Carry int       `json:"carry"`
		E     float64   `json:"energy"`
		Input float64   `json:"input"`
		Want  float64   `json:"target"`
		Sine  []float64 `json:"sine,omitempty"`
		Final []float64 `json:"final,omitempty"`
	}
	points := []point{}
	values := make([]complex128, 32)
	alpha := new(big.Rat).SetFrac(new(big.Int).Lsh(big.NewInt(7), 102),
		new(big.Int).Mul(new(big.Int).SetUint64(q[0]), new(big.Int).SetUint64(q[1])))
	a, _ := alpha.Float64()
	for _, carry := range []int{-16, -3, 0, 3, 16} {
		for _, e := range []float64{-1, -249.0 / 256, 0, 1} {
			energy := new(big.Rat).SetFloat64(e)
			x := new(big.Rat).Mul(alpha, energy)
			x.Add(x, big.NewRat(int64(carry), 1))
			x.Quo(x, big.NewRat(18, 1))
			v, _ := x.Float64()
			values[len(points)] = complex(v, 0)
			points = append(points, point{Carry: carry, E: e, Input: v, Want: 8 / math.Sqrt(9+7*e)})
		}
	}
	generator := rlwe.NewKeyGenerator(params)
	sk := generator.GenSecretKeyNew()
	rlk := generator.GenRelinearizationKeyNew(sk, rlwe.EvaluationKeyParameters{LevelQ: &[]int{inputLevel}[0]})
	encoder := ckks.NewEncoder(params)
	input := ckks.NewPlaintext(params, inputLevel)
	input.LogDimensions.Cols = 5
	if err := encoder.Encode(values, input); err != nil {
		t.Fatal(err)
	}
	ct, err := rlwe.NewEncryptor(params, sk).EncryptNew(input)
	if err != nil {
		t.Fatal(err)
	}
	decryptor := rlwe.NewDecryptor(params, sk)
	eval := ckks.NewEvaluator(params, rlwe.NewMemEvaluationKeySet(rlk))
	poly := polynomial.NewEvaluator(params, eval)
	sine := mod1.NewEvaluator(eval, poly, mod1.Parameters{
		LevelQ: inputLevel, LogDefaultScale: logScale, K: cos.K,
		LogMessageRatio: 3, DoubleAngle: 3, QDiff: cos.Diff, Sqrt2Pi: cos.Sqrt,
		Mod1Type: mod1.CosDiscrete, Mod1Poly: b277Polynomial(t, cos.Cos, true),
	})

	receipt := map[string]any{"schema": "mollu.b277.scalar-isolation.v1", "ring_degree": params.N(),
		"q": params.Q(), "p": params.P(), "qp_product": qp.String(), "input_level": ct.Level(),
		"input_scale": ct.Scale.Float64(), "slots": ct.Slots(), "profile": "stock 64,3,7 cosine only + B272 F40 degree15",
		"stock_sha256": stockHash, "fused_sha256": fusedHash, "go": runtime.Version(), "os": runtime.GOOS,
		"arch": runtime.GOARCH, "gate": 5e-4, "secret": fmt.Sprintf("%v", params.Xs()),
		"error": fmt.Sprintf("%v", params.Xe()), "relinearization_key_binary_size": rlk.BinarySize(),
		"relinearization_key_q_level": rlk.LevelQ(), "relinearization_key_p_level": rlk.LevelP(),
		"relinearization_key_rows": len(rlk.Value), "process_configuration": "GOMAXPROCS=1 GOGC=100 GOMEMLIMIT=2500MiB"}
	defer func() {
		receipt["points"] = points
		data, err := json.MarshalIndent(receipt, "", "  ")
		if err != nil {
			t.Fatal(err)
		}
		if err := os.WriteFile(output, append(data, '\n'), 0644); err != nil {
			t.Fatal(err)
		}
	}()
	decode := func(stage string, result *rlwe.Ciphertext, level int) ([]complex128, bool) {
		receipt[stage+"_level"] = result.Level()
		receipt[stage+"_scale"] = result.Scale.Float64()
		if result.Level() != level || result.Scale.Float64() != 1<<logScale ||
			result.Degree() != 1 || result.Slots() != 32 || !result.IsNTT || !result.IsBatched {
			receipt["status"] = stage + "_metadata_failure"
			return nil, false
		}
		got := make([]complex128, result.Slots())
		if err := encoder.Decode(decryptor.DecryptNew(result), got); err != nil {
			receipt["status"] = stage + "_decode_failure"
			receipt["api_error"] = err.Error()
			return nil, false
		}
		for _, word := range got {
			if !finiteB277(real(word)) || !finiteB277(imag(word)) {
				receipt["status"] = stage + "_nonfinite"
				return nil, false
			}
		}
		return got, true
	}

	wave, err := sine.EvaluateAndScaleNew(ct, 1)
	if err != nil {
		receipt["status"] = "stock_sine_api_failure"
		receipt["api_error"] = err.Error()
		return
	}
	waves, ok := decode("stock_sine", wave, 5)
	if !ok {
		return
	}
	sineError := 0.0
	for i, point := range points {
		w := waves[i]
		points[i].Sine = []float64{real(w), imag(w)}
		sineError = math.Max(sineError, cmplx.Abs(w-complex(math.Sin(2*math.Pi*a*point.E), 0)))
	}
	receipt["max_complex_sine_error"] = sineError
	result, err := poly.Evaluate(wave, b277Polynomial(t, coef, false), input.Scale)
	if err != nil {
		receipt["status"] = "fused_inverse_api_failure"
		receipt["api_error"] = err.Error()
		return
	}
	final, ok := decode("fused_inverse", result, 1)
	if !ok {
		return
	}
	maxError := 0.0
	for i, point := range points {
		v := final[i]
		points[i].Final = []float64{real(v), imag(v)}
		maxError = math.Max(maxError, cmplx.Abs(v-complex(point.Want, 0)))
	}
	receipt["max_complex_inverse_error"] = maxError
	receipt["status"] = "numerical_failure"
	if maxError <= 5e-4 {
		receipt["status"] = "passes_sampled_gate"
	}
}

func finiteB277(x float64) bool {
	return !math.IsInf(x, 0) && !math.IsNaN(x)
}
