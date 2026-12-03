package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

const (
	oddGapHeads       = 8
	oddGapInputLevel  = 19
	oddGapOutputLevel = 13
	oddGapDegree      = 47
)

type oddGapArchive struct {
	Schema   string  `json:"schema"`
	Gate     float64 `json:"gate"`
	Selected struct {
		Arm          string      `json:"arm"`
		Degree       int         `json:"degree"`
		Radii        []int       `json:"radii"`
		Coefficients [][]float64 `json:"coefficients"`
		Digest       string      `json:"coefficients_sha256_f64le"`
	} `json:"selected_ckks"`
	Moduli struct {
		Q []uint64 `json:"hypothetical_q_for_native"`
		P uint64   `json:"ordinary_one_p"`
	} `json:"counterfactual_raw_cap_comparison"`
}

type oddGapPair struct {
	Tokens  [2]int                   `json:"tokens"`
	Probes  [oddGapHeads]string      `json:"probes"`
	Target  [oddGapHeads]float64     `json:"target"`
	Weights [oddGapHeads][64]float64 `json:"head_weights"`
}

type oddGapEvent struct {
	Method      string  `json:"method"`
	LeftLevel   int     `json:"left_level"`
	RightLevel  *int    `json:"right_level,omitempty"`
	OutLevel    int     `json:"out_level"`
	OutLogScale float64 `json:"out_log2_scale"`
}

type oddGapTrace struct {
	*ckks.Evaluator
	events []oddGapEvent
}

func oddGapStart(method string, left *rlwe.Ciphertext, right rlwe.Operand) oddGapEvent {
	event := oddGapEvent{Method: method, LeftLevel: left.Level()}
	if ct, ok := right.(*rlwe.Ciphertext); ok {
		level := ct.Level()
		event.RightLevel = &level
	}
	return event
}

func (t *oddGapTrace) end(event oddGapEvent, out *rlwe.Ciphertext, err error) error {
	if err == nil {
		event.OutLevel = out.Level()
		event.OutLogScale = math.Log2(out.Scale.Float64())
		t.events = append(t.events, event)
	}
	return err
}

func (t *oddGapTrace) MulRelinNew(left *rlwe.Ciphertext, right rlwe.Operand) (*rlwe.Ciphertext, error) {
	event := oddGapStart("mul_relin", left, right)
	out, err := t.Evaluator.MulRelinNew(left, right)
	return out, t.end(event, out, err)
}

func (t *oddGapTrace) MulNew(left *rlwe.Ciphertext, right rlwe.Operand) (*rlwe.Ciphertext, error) {
	event := oddGapStart("mul_raw", left, right)
	out, err := t.Evaluator.MulNew(left, right)
	return out, t.end(event, out, err)
}

func (t *oddGapTrace) Mul(left *rlwe.Ciphertext, right rlwe.Operand, out *rlwe.Ciphertext) error {
	event := oddGapStart("mul_raw", left, right)
	return t.end(event, out, t.Evaluator.Mul(left, right, out))
}

func (t *oddGapTrace) Relinearize(ct, out *rlwe.Ciphertext) error {
	event := oddGapStart("relin", ct, nil)
	return t.end(event, out, t.Evaluator.Relinearize(ct, out))
}

func (t *oddGapTrace) Rescale(ct, out *rlwe.Ciphertext) error {
	event := oddGapStart("rescale", ct, nil)
	return t.end(event, out, t.Evaluator.Rescale(ct, out))
}

func (t *oddGapTrace) MulThenAdd(ct *rlwe.Ciphertext, value rlwe.Operand, out *rlwe.Ciphertext) error {
	event := oddGapStart("coefficient_mul_then_add", ct, value)
	return t.end(event, out, t.Evaluator.MulThenAdd(ct, value, out))
}

func oddGapTunedInput(q []uint64) rlwe.Scale {
	product := new(big.Int).SetUint64(1 << 34)
	for level := 15; level <= 19; level++ {
		power := new(big.Int).Exp(new(big.Int).SetUint64(q[level]), big.NewInt(1<<(level-15)), nil)
		product.Mul(product, power)
	}
	scale := new(big.Float).SetPrec(256).SetInt(product)
	for j := 0; j < 5; j++ {
		scale.Sqrt(scale)
	}
	return rlwe.NewScale(scale)
}

func oddGapLoad(t *testing.T, path string, dst any) string {
	t.Helper()
	b, err := os.ReadFile(path)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, json.Unmarshal(b, dst))
	hash := sha256.Sum256(b)
	return hex.EncodeToString(hash[:])
}

func oddGapPolynomial(t *testing.T, archive oddGapArchive, slots int) polynomial.PolynomialVector {
	t.Helper()
	polys := make([]bignum.Polynomial, oddGapHeads)
	mapping := make(map[int][]int, oddGapHeads)
	coefficientHash := sha256.New()
	var word [8]byte
	for h, coefficients := range archive.Selected.Coefficients {
		if len(coefficients) != oddGapDegree+1 || coefficients[oddGapDegree] == 0 || archive.Selected.Radii[h] <= 0 {
			t.Fatalf("invalid polynomial row %d", h)
		}
		for i, coefficient := range coefficients {
			if i%2 == 0 && coefficient != 0 {
				t.Fatalf("invalid even coefficient in odd row %d at %d", h, i)
			}
			binary.LittleEndian.PutUint64(word[:], math.Float64bits(coefficient))
			coefficientHash.Write(word[:])
		}
		polys[h] = bignum.NewPolynomial(bignum.Chebyshev, coefficients, [2]float64{-1, 1})
		polys[h].IsOdd, polys[h].IsEven = true, false
		for i := h; i < slots; i += oddGapHeads {
			mapping[h] = append(mapping[h], i)
		}
	}
	if hex.EncodeToString(coefficientHash.Sum(nil)) != archive.Selected.Digest {
		t.Fatal("polynomial rows did not match archived digest")
	}
	vector, err := polynomial.NewPolynomialVector(polys, mapping)
	checkSignedCKKSError(t, err)
	return vector
}

type oddGapPowerObservation struct {
	Arm                       string                  `json:"arm"`
	Tokens                    [2]int                  `json:"tokens"`
	InputLogScale             float64                 `json:"input_log2_scale"`
	InputMaxError             float64                 `json:"input_max_abs_error"`
	OutputLevel               int                     `json:"output_level"`
	OutputDegree              int                     `json:"output_degree"`
	OutputLogScale            float64                 `json:"output_log2_scale"`
	OutputLayoutPass          bool                    `json:"output_layout_pass"`
	OperationTrace            []oddGapEvent           `json:"operations"`
	OnlineWallNS              int64                   `json:"online_wall_ns"`
	OnlineCPUNS               int64                   `json:"online_process_cpu_ns"`
	AllocatedBytes            uint64                  `json:"online_allocated_bytes"`
	Error                     string                  `json:"evaluator_error,omitempty"`
	FitMaxError               float64                 `json:"fit_max_abs_error"`
	TargetMaxError            float64                 `json:"centered_sigmoid_max_abs_error"`
	MaxImaginary              float64                 `json:"max_abs_imaginary"`
	FirstHeads                [oddGapHeads][2]float64 `json:"first_replica_heads"`
	WorstHeads                [oddGapHeads][2]float64 `json:"worst_replica_heads"`
	WorstReplica              int                     `json:"worst_replica"`
	WorstFeature              int                     `json:"worst_feature"`
	TrustedFeatureMaxError    float64                 `json:"trusted_feature_max_abs_error"`
	EstimateClearFeatureError float64                 `json:"clear_fit_feature_max_abs_error"`
	TrustedFeaturePass        bool                    `json:"trusted_feature_pass"`
}

func oddGapCheck(t *testing.T, fit [oddGapHeads]complex128, pair oddGapPair, out []complex128, m *oddGapPowerObservation) {
	t.Helper()
	for i, x := range out {
		h := i % oddGapHeads
		if math.IsNaN(real(x)) || math.IsInf(real(x), 0) || math.IsNaN(imag(x)) || math.IsInf(imag(x), 0) {
			t.Fatalf("nonfinite output at slot %d", i)
		}
		m.FitMaxError = max(m.FitMaxError, cmplx.Abs(x-fit[h]))
		m.TargetMaxError = max(m.TargetMaxError, cmplx.Abs(x-complex(pair.Target[h], 0)))
		m.MaxImaginary = max(m.MaxImaginary, math.Abs(imag(x)))
		if i < oddGapHeads {
			m.FirstHeads[h] = [2]float64{real(x), imag(x)}
		}
	}
	for f := 0; f < 64; f++ {
		var errorSum complex128
		for h := range pair.Target {
			errorSum += complex(pair.Weights[h][f], 0) * (fit[h] - complex(pair.Target[h], 0))
		}
		m.EstimateClearFeatureError = max(m.EstimateClearFeatureError, cmplx.Abs(errorSum))
	}
	for i := 0; i < len(out); i += oddGapHeads {
		for f := 0; f < 64; f++ {
			var errorSum complex128
			for h := range pair.Target {
				errorSum += complex(pair.Weights[h][f], 0) * (out[i+h] - complex(pair.Target[h], 0))
			}
			if e := cmplx.Abs(errorSum); e > m.TrustedFeatureMaxError {
				m.TrustedFeatureMaxError, m.WorstReplica, m.WorstFeature = e, i/oddGapHeads, f
				for h := range pair.Target {
					m.WorstHeads[h] = [2]float64{real(out[i+h]), imag(out[i+h])}
				}
			}
		}
	}
}

func TestBatch105PackedOddGap(t *testing.T) {
	archivePath, fixturePath, output := os.Getenv("MOLLU_B105_B089"), os.Getenv("MOLLU_B105_FIXTURE"), os.Getenv("MOLLU_B105_RECEIPT")
	if archivePath == "" || fixturePath == "" || output == "" {
		t.Skip("requires the two archived public fixtures and a fresh output path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" {
		t.Fatal("Batch 105 expects GOMAXPROCS=2 and GOGC=100")
	}
	var archive oddGapArchive
	archiveSHA := oddGapLoad(t, archivePath, &archive)
	if archive.Schema != "mollu/batch-089/two-token-lut/v1" || archive.Gate != 5e-4 ||
		archive.Selected.Degree != oddGapDegree || archive.Selected.Arm != "per_head_radius" ||
		len(archive.Moduli.Q) != 21 || len(archive.Selected.Coefficients) != oddGapHeads || len(archive.Selected.Radii) != oddGapHeads {
		t.Fatal("invalid archived parameters and odd fit")
	}
	var fixture struct {
		Schema     string       `json:"schema"`
		ArchiveSHA string       `json:"b089_sha256"`
		Pairs      []oddGapPair `json:"model_pairs"`
		Probes     []mvbProbe   `json:"probes"`
	}
	fixtureSHA := oddGapLoad(t, fixturePath, &fixture)
	if fixture.Schema != "mollu/batch-097/fixture/v1" || len(fixture.Pairs) != 4 || fixture.ArchiveSHA != archiveSHA {
		t.Fatal("invalid fixture or archive linkage")
	}
	words := make(map[string]int64)
	for _, probe := range fixture.Probes {
		words[probe.Label] = probe.GapWord
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 15, RingType: ring.Standard,
		Q: archive.Moduli.Q, P: []uint64{archive.Moduli.P}, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	vector := oddGapPolynomial(t, archive, params.MaxSlots())
	keygen := rlwe.NewKeyGenerator(params)
	key := keygen.GenSecretKeyNew()
	bank := keygen.GenRelinearizationKeyNew(key)
	trace := &oddGapTrace{Evaluator: ckks.NewEvaluator(params, rlwe.NewMemEvaluationKeySet(bank))}
	eval := polynomial.NewEvaluator(params, trace.Evaluator)
	eval.Evaluator.Evaluator = trace
	encoder := ckks.NewEncoder(params)
	encryptor, decryptor := rlwe.NewEncryptor(params, key), rlwe.NewDecryptor(params, key)
	names := [2]string{"nominal", "tuned"}
	scales := [2]rlwe.Scale{params.DefaultScale(), oddGapTunedInput(archive.Moduli.Q)}
	var observations []oddGapPowerObservation
	for row, pair := range fixture.Pairs {
		var input [oddGapHeads]float64
		var fit [oddGapHeads]complex128
		for h, probe := range pair.Probes {
			x, ok := words[probe]
			if !ok {
				t.Fatalf("unknown fixture probe %q", probe)
			}
			input[h] = math.Ldexp(float64(x), -40) / float64(archive.Selected.Radii[h])
			if math.Abs(input[h]) > 1 {
				t.Fatalf("input outside the archived radius at %q", probe)
			}
			fit[h] = storiesChebyshev(archive.Selected.Coefficients[h], complex(input[h], 0))
		}
		packed := make([]float64, params.MaxSlots())
		for i := range packed {
			packed[i] = input[i%oddGapHeads]
		}
		for k := range names {
			i := (row + k) % len(names)
			pt := ckks.NewPlaintext(params, oddGapInputLevel)
			pt.Scale = scales[i]
			checkSignedCKKSError(t, encoder.Encode(packed, pt))
			ct, err := encryptor.EncryptNew(pt)
			checkSignedCKKSError(t, err)
			if row == 0 {
				trace.events = nil
				_, _ = eval.Evaluate(ct, vector, params.DefaultScale())
			}
			o := oddGapPowerObservation{Arm: names[i], Tokens: pair.Tokens, InputLogScale: scales[i].Log2()}
			decoded := make([]complex128, params.MaxSlots())
			checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(ct), decoded))
			for j, x := range decoded {
				o.InputMaxError = max(o.InputMaxError, cmplx.Abs(x-complex(packed[j], 0)))
			}
			trace.events = nil
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			start := time.Now()
			out, err := eval.Evaluate(ct, vector, params.DefaultScale())
			o.OnlineWallNS, o.OnlineCPUNS = time.Since(start).Nanoseconds(), mvbCPU(t)-cpu
			runtime.ReadMemStats(&after)
			o.AllocatedBytes, o.OperationTrace = after.TotalAlloc-before.TotalAlloc, trace.events
			if err != nil {
				o.Error = err.Error()
			} else {
				o.OutputLevel, o.OutputDegree, o.OutputLogScale = out.Level(), out.Degree(), out.Scale.Log2()
				o.OutputLayoutPass = out.Level() == oddGapOutputLevel && out.Degree() == 1 &&
					out.Scale.InDelta(params.DefaultScale(), 100) && out.IsBatched && out.IsNTT &&
					!out.IsMontgomery && out.LogDimensions == params.LogMaxDimensions()
				checkSignedCKKSError(t, encoder.Decode(decryptor.DecryptNew(out), decoded))
				oddGapCheck(t, fit, pair, decoded, &o)
				o.TrustedFeaturePass = o.OutputLayoutPass && o.TrustedFeatureMaxError <= archive.Gate
			}
			observations = append(observations, o)
			t.Logf("%v %s level %d feature error %.8g pass %t evaluator error %q", pair.Tokens, o.Arm,
				o.OutputLevel, o.TrustedFeatureMaxError, o.TrustedFeaturePass, o.Error)
		}
	}
	executable, err := os.Executable()
	checkSignedCKKSError(t, err)
	contents, err := os.ReadFile(executable)
	checkSignedCKKSError(t, err)
	binaryHash := sha256.Sum256(contents)
	sources := make(map[string]string)
	for _, name := range []string{"go.sum", "stories_odd_gap_gate_test.go", "stories_ffn_ckks_test.go", "stories_masked_multivalue_test.go"} {
		data, err := os.ReadFile(name)
		checkSignedCKKSError(t, err)
		digest := sha256.Sum256(data)
		sources[name] = hex.EncodeToString(digest[:])
	}
	file, err := os.OpenFile(output, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0600)
	checkSignedCKKSError(t, err)
	defer file.Close()
	encoderJSON := json.NewEncoder(file)
	encoderJSON.SetIndent("", "  ")
	checkSignedCKKSError(t, encoderJSON.Encode(map[string]any{
		"schema": "mollu/batch-105/packed-odd-gap/v1", "archive_sha256": archiveSHA, "fixture_sha256": fixtureSHA,
		"binary_sha256": hex.EncodeToString(binaryHash[:]), "source_sha256": sources,
		"q": params.Q(), "p": params.P(), "ring_degree": params.N(),
		"slots": params.MaxSlots(), "input_level": oddGapInputLevel, "target_output_level": oddGapOutputLevel,
		"target_log2_scale": params.LogDefaultScale(), "relin_level_q": bank.LevelQ(), "relin_level_p": bank.LevelP(),
		"serialized_relin_bytes": bank.BinarySize(), "go_version": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "observations": observations,
	}))
}
