package quantized

import (
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"os"
	"runtime"
	"slices"
	"strconv"
	"syscall"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const coefficientDigitsAnchor = 32

type coefficientDigitsEvaluator interface {
	MulNew(*rlwe.Ciphertext, rlwe.Operand) (*rlwe.Ciphertext, error)
	Add(*rlwe.Ciphertext, rlwe.Operand, *rlwe.Ciphertext) error
}

type coefficientDigitsOperands struct {
	linear, edge, bias *rlwe.Plaintext
	linearNTT, edgeNTT ring.Poly
}

type coefficientDigitsArm struct {
	name             string
	stride           int
	logScale         int
	plaintextModulus uint64
	centered         bool
	params           *rlwe.Parameters
	ringQ            *ring.Ring
	encode           func([]int64, int) (*rlwe.Plaintext, error)
	decode           func(*rlwe.Plaintext, int) ([]float64, error)
	stockDecode      func(*rlwe.Plaintext, int) ([]float64, error)
	encryptor        *rlwe.Encryptor
	decryptor        *rlwe.Decryptor
	eval             coefficientDigitsEvaluator
	scratch          [3]ring.Poly
	operands         []coefficientDigitsOperands
}

func coefficientDigitsExponent(index, stride int) int {
	word, place := 0, stride
	for range 6 {
		word += (index & 1) * place
		index >>= 1
		place *= 3
	}
	return word
}

func coefficientDigitsAddMonomial(coefficients []int64, exponent int, value int64) {
	n := len(coefficients)
	position := exponent % (2 * n)
	if position < 0 {
		position += 2 * n
	}
	if position >= n {
		position -= n
		value = -value
	}
	coefficients[position] += value
}

func coefficientDigitsInput(pixels []int64, n, stride int) []int64 {
	poly := make([]int64, n)
	for i := range digitsFeatures - 1 {
		j := (coefficientDigitsAnchor + i) % digitsFeatures
		poly[coefficientDigitsExponent(i, stride)] = pixels[j] - pixels[(j+1)%digitsFeatures]
	}
	poly[coefficientDigitsExponent(digitsFeatures-1, stride)] = pixels[coefficientDigitsAnchor]
	return poly
}

func coefficientDigitsLogScale(p ckks.Parameters, f centeredDigitsFixture) int {
	var radius int64
	for _, point := range f.ExtremalCases {
		for i, score := range point.Scores {
			centered := score - f.Midpoint[i]
			radius = max(radius, centered, -centered)
		}
	}
	q := p.RingQ().ModulusAtLevel[p.MaxLevel()]
	required := big.NewInt(2 * (radius + 1))
	logScale := -1
	for required.Cmp(q) < 0 {
		logScale++
		required.Lsh(required, 2)
	}
	return logScale
}

func newCoefficientDigitsArm(t *testing.T, base ckks.Parameters, f centeredDigitsFixture, name string, stride int) *coefficientDigitsArm {
	t.Helper()
	return newCoefficientDigitsLift(t, base, f, name, stride, digitsT, false)
}

func newCoefficientDigitsLift(t *testing.T, base ckks.Parameters, f centeredDigitsFixture, name string, stride int, plaintextModulus uint64, centered bool) *coefficientDigitsArm {
	t.Helper()
	a := &coefficientDigitsArm{name: name, stride: stride, plaintextModulus: plaintextModulus, centered: centered, params: base.GetRLWEParameters(), ringQ: base.RingQ()}
	if !((base.N() == 4096 && stride == 5) || (base.N() == 8192 && stride == 10)) || len(base.P()) != 0 {
		t.Fatal("unexpected geometry or special-prime basis for coefficient inference")
	}
	if name == "bgv" {
		p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
			LogN: base.LogN(), Q: base.Q(), Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: plaintextModulus,
		})
		checkSignedCKKSError(t, err)
		a.params, a.ringQ = p.GetRLWEParameters(), p.RingQ()
		enc := bgv.NewEncoder(p)
		tInverse := new(big.Int).ModInverse(new(big.Int).SetUint64(plaintextModulus), a.ringQ.ModulusAtLevel[p.MaxLevel()])
		if tInverse == nil || p.RingT().N() != p.N() {
			t.Fatal("BGV needs a unit T and an unstrided coefficient decoder")
		}
		a.encode = func(values []int64, _ int) (*rlwe.Plaintext, error) {
			pt := bgv.NewPlaintext(p, p.MaxLevel())
			pt.IsBatched = false
			if centered {
				if err := coefficientDigitsEmbed(a.ringQ, values, pt.Value); err != nil {
					return nil, err
				}
				a.ringQ.MulScalarBigint(pt.Value, tInverse, pt.Value)
				a.ringQ.NTT(pt.Value, pt.Value)
				return pt, nil
			}
			return pt, enc.Encode(values, pt)
		}
		a.decode = func(pt *rlwe.Plaintext, count int) ([]float64, error) {
			words := make([]uint64, p.N())
			if err := enc.Decode(pt, words); err != nil {
				return nil, err
			}
			out := make([]float64, count)
			for i, word := range words[:count] {
				centered := int64(word)
				if word > plaintextModulus/2 {
					centered -= int64(plaintextModulus)
				}
				out[i] = float64(centered)
			}
			return out, nil
		}
		a.eval = bgv.NewEvaluator(p, nil, false)
	} else if name == "ckks" {
		a.logScale = coefficientDigitsLogScale(base, f)
		if a.logScale < 0 {
			t.Fatal("ciphertext modulus cannot center the integer scores")
		}
		enc := ckks.NewEncoder(base)
		a.encode = func(values []int64, logScale int) (*rlwe.Plaintext, error) {
			floats := make([]float64, len(values))
			for i, word := range values {
				floats[i] = float64(word)
			}
			pt := ckks.NewPlaintext(base, base.MaxLevel())
			pt.IsBatched, pt.Scale = false, rlwe.NewScale(math.Ldexp(1, logScale))
			return pt, enc.Encode(floats, pt)
		}
		a.decode = func(pt *rlwe.Plaintext, count int) ([]float64, error) {
			out := make([]float64, count)
			return out, enc.Decode(pt, out)
		}
		a.eval = ckks.NewEvaluator(base, nil)
	} else {
		t.Fatalf("unsupported coefficient scheme %q", name)
	}
	gen := rlwe.NewKeyGenerator(a.params)
	sk := gen.GenSecretKeyNew()
	a.encryptor = rlwe.NewEncryptor(a.params, sk)
	a.decryptor = rlwe.NewDecryptor(a.params, sk)
	for i := range a.scratch {
		a.scratch[i] = a.ringQ.NewPoly()
	}
	a.prepare(t, f)
	return a
}

// Lift small signed integers directly into the ciphertext basis. The
// canonical coefficient encoder first takes the unsigned residue mod T.
func coefficientDigitsEmbed(r *ring.Ring, values []int64, destination ring.Poly) error {
	if len(values) > r.N() || destination.N() != r.N() || destination.Level() != r.Level() {
		return fmt.Errorf("coefficient operation has incompatible degree or level")
	}
	for level, subring := range r.SubRings[:r.Level()+1] {
		q := int64(subring.Modulus)
		for i, value := range values {
			if value <= -q || value >= q {
				return fmt.Errorf("coefficient %d exceeds a single Q limb", i)
			}
			if value < 0 {
				value += q
			}
			destination.Coeffs[level][i] = uint64(value)
		}
		clear(destination.Coeffs[level][len(values):])
	}
	return nil
}

func (a *coefficientDigitsArm) prepare(t *testing.T, f centeredDigitsFixture) {
	t.Helper()
	for first := 0; first < digitsClasses; first += a.stride {
		linear, edge, bias := make([]int64, a.params.N()), make([]int64, a.params.N()), make([]int64, a.stride)
		for local := range a.stride {
			c := first + local
			if f.Edge[c][coefficientDigitsAnchor-1] != 0 {
				t.Fatal("the omitted closing edge has nonzero weight")
			}
			var tail int64
			for i := digitsFeatures - 1; i >= 0; i-- {
				j := (coefficientDigitsAnchor + i) % digitsFeatures
				exponent := coefficientDigitsExponent(i, a.stride)
				coefficientDigitsAddMonomial(linear, local-exponent, -tail)
				coefficientDigitsAddMonomial(edge, local-2*exponent, f.Edge[c][j])
				tail += f.Linear[c][j]
			}
			coefficientDigitsAddMonomial(linear, local-coefficientDigitsExponent(digitsFeatures-1, a.stride), tail)
			bias[local] = f.Bias[c] - f.Midpoint[c]
		}
		l, err := a.encode(linear, a.logScale)
		checkSignedCKKSError(t, err)
		e, err := a.encode(edge, 0)
		checkSignedCKKSError(t, err)
		b, err := a.encode(bias, 2*a.logScale)
		checkSignedCKKSError(t, err)
		operands := coefficientDigitsOperands{linear: l, edge: e, bias: b, linearNTT: l.Value, edgeNTT: e.Value}
		if a.name == "bgv" {
			// Ordinary BGV applies T in each tensor product. Combine the
			// one or two factors of T into the two public operands.
			operands.linearNTT, operands.edgeNTT = a.ringQ.NewPoly(), a.ringQ.NewPoly()
			a.ringQ.MulScalar(l.Value, a.plaintextModulus, operands.linearNTT)
			a.ringQ.MulScalar(e.Value, a.plaintextModulus*a.plaintextModulus, operands.edgeNTT)
		}
		a.operands = append(a.operands, operands)
	}
}

func (a *coefficientDigitsArm) evaluate(input *rlwe.Ciphertext) []*rlwe.Ciphertext {
	r := a.ringQ
	c0, c1, u := a.scratch[0], a.scratch[1], a.scratch[2]
	r.MForm(input.Value[0], c0)
	r.MForm(input.Value[1], c1)
	outputs := make([]*rlwe.Ciphertext, len(a.operands))
	for i, weights := range a.operands {
		out := rlwe.NewCiphertext(a.params, 2, input.Level())
		out.MetaData = input.MetaData.CopyNew()
		out.Scale = input.Scale.Mul(input.Scale)
		body, linear, square := out.Value[0], out.Value[1], out.Value[2]
		r.MulCoeffsMontgomery(c0, weights.edgeNTT, u)
		r.Add(u, weights.linearNTT, body)
		r.MulCoeffsMontgomery(c0, body, body)
		r.Add(body, weights.bias.Value, body)
		r.Add(u, u, linear)
		r.Add(linear, weights.linearNTT, linear)
		r.MulCoeffsMontgomery(c1, linear, linear)
		r.MulCoeffsMontgomery(c1, weights.edgeNTT, square)
		r.MulCoeffsMontgomery(c1, square, square)
		outputs[i] = out
	}
	return outputs
}

func (a *coefficientDigitsArm) checkStock(t *testing.T, input *rlwe.Ciphertext, outputs []*rlwe.Ciphertext) {
	t.Helper()
	sq, err := a.eval.MulNew(input, input)
	checkSignedCKKSError(t, err)
	for group, weights := range a.operands {
		ref, err := a.eval.MulNew(sq, weights.edge)
		checkSignedCKKSError(t, err)
		linear, err := a.eval.MulNew(input, weights.linear)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, a.eval.Add(ref, linear, ref))
		checkSignedCKKSError(t, a.eval.Add(ref, weights.bias, ref))
		out := outputs[group]
		if out.Degree() != ref.Degree() || out.Level() != ref.Level() || out.Scale.Cmp(ref.Scale) != 0 ||
			out.IsBatched != ref.IsBatched || out.IsNTT != ref.IsNTT || out.IsMontgomery != ref.IsMontgomery {
			t.Fatalf("%s group %d differs from stock metadata", a.name, group)
		}
		for component := range out.Value {
			for level, coeffs := range out.Value[component].Coeffs {
				if !slices.Equal(coeffs, ref.Value[component].Coeffs[level]) {
					t.Fatalf("%s factored and stock NTT coefficients differ at group=%d component=%d level=%d", a.name, group, component, level)
				}
			}
		}
	}
}

type coefficientDigitsSample struct {
	EncodeNS       int64   `json:"client_layout_encode_ns"`
	EncryptNS      int64   `json:"encrypt_ns"`
	OnlineNS       int64   `json:"online_ns"`
	DecryptNS      int64   `json:"decrypt_ns"`
	DecodeNS       int64   `json:"decode_and_recover_ns"`
	CompleteNS     int64   `json:"complete_phase_ns"`
	InputBytes     int64   `json:"input_serialized_bytes"`
	OutputBytes    int64   `json:"output_serialized_bytes"`
	MaxRawError    float64 `json:"max_absolute_raw_score_error"`
	AllScoresMatch bool    `json:"all_scores_pass"`
}

func (a *coefficientDigitsArm) sample(t *testing.T, f centeredDigitsFixture, point centeredDigitsCase, validateStock bool) coefficientDigitsSample {
	t.Helper()
	return a.sampleRelease(t, f, point, point.Scores, false, validateStock)
}

func (a *coefficientDigitsArm) sampleRelease(t *testing.T, f centeredDigitsFixture, point centeredDigitsCase, want []int64, recoverTotal, validateStock bool) coefficientDigitsSample {
	t.Helper()
	start := time.Now()
	pt, err := a.encode(coefficientDigitsInput(point.Pixels, a.params.N(), a.stride), a.logScale)
	enc := time.Now()
	checkSignedCKKSError(t, err)
	input, err := a.encryptor.EncryptNew(pt)
	checkSignedCKKSError(t, err)
	encrypted := time.Now()
	outputs := a.evaluate(input)
	evaluated := time.Now()
	plaintexts := make([]*rlwe.Plaintext, len(outputs))
	for group, out := range outputs {
		plaintexts[group] = a.decryptor.DecryptNew(out)
	}
	decrypted := time.Now()
	scores := make([]float64, 0, digitsClasses)
	for group, plaintext := range plaintexts {
		values, err := a.decode(plaintext, a.stride)
		checkSignedCKKSError(t, err)
		for local, value := range values {
			scores = append(scores, value+float64(f.Midpoint[group*a.stride+local]))
		}
	}
	if recoverTotal {
		for _, score := range scores[:digitsClasses-1] {
			scores[digitsClasses-1] -= score
		}
	}
	var rounded [digitsClasses]int64
	if a.stockDecode != nil {
		for i, score := range scores {
			rounded[i] = int64(math.Round(score))
		}
	}
	decoded := time.Now()
	if validateStock {
		a.checkStock(t, input, outputs)
		if a.centered {
			coefficientDigitsFreshError(t, a, input, pt)
		}
		if a.stockDecode != nil {
			for _, plaintext := range plaintexts {
				native, err := a.stockDecode(plaintext, a.stride)
				checkSignedCKKSError(t, err)
				selected, err := a.decode(plaintext, a.stride)
				checkSignedCKKSError(t, err)
				for i, value := range selected {
					if !(math.Abs(value-native[i]) <= 1e-10) {
						t.Fatalf("selected decoder and stock disagree: %.12g vs %.12g", value, native[i])
					}
				}
			}
		}
	}
	sample := coefficientDigitsSample{
		EncodeNS: enc.Sub(start).Nanoseconds(), EncryptNS: encrypted.Sub(enc).Nanoseconds(),
		OnlineNS: evaluated.Sub(encrypted).Nanoseconds(), DecryptNS: decrypted.Sub(evaluated).Nanoseconds(),
		DecodeNS: decoded.Sub(decrypted).Nanoseconds(), CompleteNS: decoded.Sub(start).Nanoseconds(),
		InputBytes: signedCKKSWireBytes(t, input), AllScoresMatch: true,
	}
	for _, out := range outputs {
		sample.OutputBytes += signedCKKSWireBytes(t, out)
	}
	limit := 0.0
	if a.name == "ckks" {
		limit = 0.25
	}
	for i, score := range scores {
		d := math.Abs(score - float64(want[i]))
		if math.IsNaN(d) || math.IsInf(d, 0) {
			t.Fatal("nonfinite score residual")
		}
		sample.MaxRawError = max(sample.MaxRawError, d)
		sample.AllScoresMatch = sample.AllScoresMatch && d <= limit
		if a.stockDecode != nil && rounded[i] != want[i] {
			sample.AllScoresMatch = false
		}
	}
	return sample
}

func coefficientDigitsFreshError(t *testing.T, a *coefficientDigitsArm, c *rlwe.Ciphertext, pt *rlwe.Plaintext) int64 {
	t.Helper()
	phase := a.decryptor.DecryptNew(c)
	residual := a.ringQ.NewPoly()
	a.ringQ.Sub(phase.Value, pt.Value, residual)
	a.ringQ.INTT(residual, residual)
	var peak int64
	for level, words := range residual.Coeffs {
		q := a.ringQ.SubRings[level].Modulus
		for _, word := range words {
			x := int64(word)
			if word > q/2 {
				x -= int64(q)
			}
			peak = max(peak, x, -x)
		}
	}
	if peak > 19 {
		t.Fatalf("fresh symmetric coefficient noise exceeds the bound: %d", peak)
	}
	return peak
}

func coefficientDigitsBase(t *testing.T, logN, logQ int) ckks.Parameters {
	t.Helper()
	shape := []int{logQ}
	if logQ == 88 {
		shape = []int{44, 44}
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: logN, LogQ: shape, LogDefaultScale: 20})
	checkSignedCKKSError(t, err)
	return p
}

func coefficientDigitsReceipt(t *testing.T, path string, fields map[string]any) {
	t.Helper()
	file, err := os.OpenFile(path, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
	checkSignedCKKSError(t, err)
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	checkSignedCKKSError(t, writer.Encode(fields))
	checkSignedCKKSError(t, file.Close())
}

func TestBatch043CoefficientDigitsScreen(t *testing.T) {
	path := os.Getenv("MOLLU_COEFFICIENT_043_SCREEN")
	if path == "" {
		t.Skip("set MOLLU_COEFFICIENT_043_SCREEN to an unused receipt path")
	}
	f, modelHash := loadCenteredDigits(t)
	fixtures := append(append([]centeredDigitsCase{}, f.Cases[:24]...), f.ExtremalCases...)
	var results []map[string]any
	for _, logN := range []int{12, 13} {
		stride := 5 << (logN - 12)
		for _, logQ := range []int{52, 56, 60, 88} {
			p := coefficientDigitsBase(t, logN, logQ)
			for _, scheme := range []string{"bgv", "ckks"} {
				a := newCoefficientDigitsArm(t, p, f, scheme, stride)
				var maxError float64
				var failed []int
				for index, point := range fixtures {
					sample := a.sample(t, f, point, true)
					maxError = max(maxError, sample.MaxRawError)
					if !sample.AllScoresMatch {
						failed = append(failed, index)
					}
				}
				results = append(results, map[string]any{
					"scheme": scheme, "degree": p.N(), "class_stride": stride, "q_log_size_request": logQ,
					"q": p.Q(), "p": p.P(), "xs": p.Xs(), "xe": p.Xe(), "input_log2_scale": a.logScale,
					"complete_records": len(fixtures), "failed_fixture_indices": failed, "maximum_raw_score_error": maxError,
					"stock_bitwise_matching_records": len(fixtures), "passed": len(failed) == 0,
				})
			}
		}
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-043-coefficient-screen/v1", "results": results,
		"model_sha256": fmt.Sprintf("%x", modelHash), "goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
		"fixture_order":         "first 24 held-out, followed by 20 extrema",
		"bgv_plaintext_modulus": digitsT, "draws_per_row": 1,
	})
}

func coefficientDigitsProcessNS(t *testing.T) int64 {
	t.Helper()
	var usage syscall.Rusage
	checkSignedCKKSError(t, syscall.Getrusage(syscall.RUSAGE_SELF, &usage))
	return syscall.TimevalToNsec(usage.Utime) + syscall.TimevalToNsec(usage.Stime)
}

func TestBatch043CoefficientDigitsTiming(t *testing.T) {
	path := os.Getenv("MOLLU_COEFFICIENT_043_TIMING")
	if path == "" {
		t.Skip("set MOLLU_COEFFICIENT_043_TIMING to an unused receipt path")
	}
	logN, err := strconv.Atoi(os.Getenv("MOLLU_COEFFICIENT_043_LOG_N"))
	checkSignedCKKSError(t, err)
	logQ, err := strconv.Atoi(os.Getenv("MOLLU_COEFFICIENT_043_LOG_Q"))
	checkSignedCKKSError(t, err)
	if runtime.GOMAXPROCS(0) != 1 || (logN != 12 && logN != 13) || !slices.Contains([]int{52, 56, 60, 88}, logQ) {
		t.Fatal("timing requires one process thread and a screened profile")
	}
	f, modelHash := loadCenteredDigits(t)
	p := coefficientDigitsBase(t, logN, logQ)
	stride := 5 << (logN - 12)
	var blocks []map[string]any
	start := time.Now()
	gate := true
	for keyBlock := range 4 {
		order := [2]string{"bgv", "ckks"}
		if keyBlock == 1 || keyBlock == 2 {
			order = [2]string{"ckks", "bgv"}
		}
		for _, name := range order {
			prepare := time.Now()
			a := newCoefficientDigitsArm(t, p, f, name, stride)
			setup := time.Since(prepare).Nanoseconds()
			warm := a.sample(t, f, f.ExtremalCases[keyBlock], true)
			gate = gate && warm.AllScoresMatch
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := coefficientDigitsProcessNS(t)
			samples := make([]coefficientDigitsSample, 0, 8)
			for _, point := range f.Cases[24:] {
				sample := a.sample(t, f, point, false)
				gate = gate && sample.AllScoresMatch
				samples = append(samples, sample)
			}
			cpu = coefficientDigitsProcessNS(t) - cpu
			runtime.ReadMemStats(&after)
			blocks = append(blocks, map[string]any{
				"scheme": name, "key_block": keyBlock, "input_log2_scale": a.logScale, "samples": samples,
				"allocated_bytes_sample_loop": after.TotalAlloc - before.TotalAlloc, "sample_loop_gc": after.NumGC - before.NumGC,
				"setup_ns": setup, "sample_loop_process_cpu_ns": cpu, "warmup": warm,
			})
		}
	}
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-043-coefficient-timing/v1", "blocks": blocks, "accuracy_gate": gate,
		"model_sha256": fmt.Sprintf("%x", modelHash), "goos": runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(),
		"degree": p.N(), "class_stride": stride, "q": p.Q(), "p": p.P(), "bgv_plaintext_modulus": digitsT,
		"evaluation_key_bytes": 0, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"),
		"scope_complete_phase":              "coefficient layout through decoded restored scores; excludes setup, accuracy gate, and serialization",
		"scope_online":                      "factored NTT evaluation with allocated degree-two outputs",
		"scope_process_cpu_and_allocations": "whole sample loop, including gates and untimed serialization",
		"started_at":                        start.UTC(), "finished_at": time.Now().UTC(), "timing_eligibility": "diagnostic, no host reservation",
	})
	if !gate {
		t.Fatal("confirmation missed at least one raw score gate; disqualify timing ranking")
	}
}
