package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const (
	digitsFeatures = 64
	digitsClasses  = 10
	digitsPairs    = digitsClasses / 2
	digitsT        = 65537
	digitsDenom    = 4096
	digitsInputLog = 29
)

type centeredDigitsCase struct {
	Pixels []int64
	Scores []int64
	Label  int
}

type centeredDigitsFixture struct {
	Linear, Edge   [][]int64
	Bias, Midpoint []int64
	Cases          []centeredDigitsCase
	ExtremalCases  []centeredDigitsCase `json:"extremal_cases"`
	ScoreScale     int                  `json:"score_scale"`
}

func loadCenteredDigits(t *testing.T) (centeredDigitsFixture, [32]byte) {
	t.Helper()
	raw, err := os.ReadFile("../../benchmarks/batch-040-centered-digits-model.json")
	checkSignedCKKSError(t, err)
	var f centeredDigitsFixture
	checkSignedCKKSError(t, json.Unmarshal(raw, &f))
	if len(f.Linear) != digitsClasses || len(f.Edge) != digitsClasses || len(f.Bias) != digitsClasses ||
		len(f.Midpoint) != digitsClasses || len(f.Cases) != 32 || len(f.ExtremalCases) != 2*digitsClasses || f.ScoreScale != digitsDenom {
		t.Fatal("unexpected centered classifier fixture shape")
	}
	for class := range digitsClasses {
		if len(f.Linear[class]) != digitsFeatures || len(f.Edge[class]) != digitsFeatures {
			t.Fatalf("incorrect feature width for class %d", class)
		}
	}
	for _, cases := range [][]centeredDigitsCase{f.Cases, f.ExtremalCases} {
		for _, c := range cases {
			if len(c.Pixels) != digitsFeatures || len(c.Scores) != digitsClasses {
				t.Fatal("incorrect encrypted fixture input or output width")
			}
			for _, value := range c.Pixels {
				if value < 0 || value > 16 {
					t.Fatalf("fixture pixel outside 0..16: %d", value)
				}
			}
			for class, target := range c.Scores {
				got := f.Bias[class]
				for i, value := range c.Pixels {
					delta := value - c.Pixels[(i+1)%digitsFeatures]
					got += f.Linear[class][i]*value + f.Edge[class][i]*delta*delta
				}
				centered := got - f.Midpoint[class]
				if got != target || centered < -digitsT/2 || centered > digitsT/2 {
					t.Fatalf("fixture score mismatch or out of centered range for class %d: %d wanted %d", class, got, target)
				}
			}
		}
	}
	return f, sha256.Sum256(raw)
}

// Both schemes use the same evaluator graph and six rotation steps. The
// Lattigo generic InnerSum key helper also lists a full-period rotation,
// which its power-of-two path does not access.
type centeredDigitsEvaluator interface {
	SubNew(*rlwe.Ciphertext, rlwe.Operand) (*rlwe.Ciphertext, error)
	MulRelinNew(*rlwe.Ciphertext, rlwe.Operand) (*rlwe.Ciphertext, error)
	MulNew(*rlwe.Ciphertext, rlwe.Operand) (*rlwe.Ciphertext, error)
	MulThenAdd(*rlwe.Ciphertext, rlwe.Operand, *rlwe.Ciphertext) error
	InnerSum(*rlwe.Ciphertext, int, int, *rlwe.Ciphertext) error
	Add(*rlwe.Ciphertext, rlwe.Operand, *rlwe.Ciphertext) error
}

type centeredDigitsArm struct {
	name               string
	queries            int
	edgeLog            int
	params             *rlwe.Parameters
	keys               *rlwe.MemEvaluationKeySet
	keyIssueNS         int64
	rotations          []uint64
	metadata           ring.Dimensions
	scale              rlwe.Scale
	encoder            func([]int64, []int64, int, int) (*rlwe.Plaintext, error)
	decoder            func(*rlwe.Plaintext) ([]complex128, error)
	rotate             func(*rlwe.Ciphertext, int) (*rlwe.Ciphertext, error)
	encryptor          *rlwe.Encryptor
	decryptor          *rlwe.Decryptor
	eval               centeredDigitsEvaluator
	linear, edge, bias [digitsPairs]*rlwe.Plaintext
}

func newCenteredDigitsArm(t *testing.T, base ckks.Parameters, name string, queries, edgeLog int) *centeredDigitsArm {
	t.Helper()
	if name == "bgv" {
		return newCenteredDigitsBGVVariant(t, base, queries, digitsT, false)
	}
	a := &centeredDigitsArm{name: name, queries: queries, edgeLog: edgeLog}
	slots := digitsFeatures * queries
	a.params = base.GetRLWEParameters()
	a.metadata = ring.Dimensions{Cols: bits.TrailingZeros(uint(slots))}
	a.scale = rlwe.NewScale(math.Ldexp(1, 2*digitsInputLog+a.edgeLog))
	enc := ckks.NewEncoder(base)
	a.encoder = func(first, second []int64, denom, logScale int) (*rlwe.Plaintext, error) {
		values := make([]complex128, slots)
		for i, value := range first {
			var imaginary int64
			if second != nil {
				imaginary = second[i]
			}
			values[i] = complex(float64(value)/float64(denom), float64(imaginary)/float64(denom))
		}
		pt := ckks.NewPlaintext(base, base.MaxLevel())
		pt.LogDimensions, pt.Scale = a.metadata, rlwe.NewScale(math.Ldexp(1, logScale))
		return pt, enc.Encode(values, pt)
	}
	a.decoder = func(pt *rlwe.Plaintext) ([]complex128, error) {
		out := make([]complex128, slots)
		if err := enc.Decode(pt, out); err != nil {
			return nil, err
		}
		for i := range out {
			out[i] *= digitsDenom
		}
		return out, nil
	}
	a.issueKeys()
	eval := ckks.NewEvaluator(base, a.keys)
	a.eval, a.rotate = eval, eval.RotateNew
	return a
}

func newCenteredDigitsBGVVariant(t *testing.T, base ckks.Parameters, queries int, plaintextModulus uint64, scaleInvariant bool) *centeredDigitsArm {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: base.LogN(), Q: base.Q(), P: base.P(), Xs: base.Xs(), Xe: base.Xe(), PlaintextModulus: plaintextModulus,
	})
	checkSignedCKKSError(t, err)
	slots, rowWidth := digitsFeatures*queries, p.MaxDimensions().Cols
	if p.MaxSlots() != p.N() || rowWidth%slots != 0 {
		t.Fatal("profile must contain two complete batching rows with the logical period")
	}
	a := &centeredDigitsArm{
		name: "bgv", queries: queries, params: p.GetRLWEParameters(), metadata: p.LogMaxDimensions(), scale: p.DefaultScale(),
	}
	if scaleInvariant {
		// The backend's square scale is s²/(-Q mod T). Choose s=-Q mod T
		// so that the linear and quadratic terms keep the same scale.
		q := p.RingQ().ModulusAtLevel[p.MaxLevel()]
		s := new(big.Int).Neg(q)
		s.Mod(s, new(big.Int).SetUint64(plaintextModulus))
		a.scale = p.NewScale(s)
		if a.scale.Uint64() == 0 || bgv.MulScaleInvariant(p, a.scale, a.scale, p.MaxLevel()).Cmp(a.scale) != 0 {
			t.Fatal("scale-invariant square must retain the input scale")
		}
	}
	enc := bgv.NewEncoder(p)
	a.encoder = func(first, second []int64, denom, _ int) (*rlwe.Plaintext, error) {
		pt := bgv.NewPlaintext(p, p.MaxLevel())
		if second == nil || denom == digitsDenom { // input or centered bias
			pt.Scale = a.scale
		}
		if second == nil {
			second = first
		}
		lanes := make([]int64, p.MaxSlots())
		for i := 0; i < rowWidth; i += slots {
			copy(lanes[i:i+slots], first)
			copy(lanes[i+rowWidth:i+rowWidth+slots], second)
		}
		return pt, enc.Encode(lanes, pt)
	}
	a.decoder = func(pt *rlwe.Plaintext) ([]complex128, error) {
		lanes := make([]uint64, p.MaxSlots())
		if err := enc.Decode(pt, lanes); err != nil {
			return nil, err
		}
		center := func(value uint64) float64 {
			if value > plaintextModulus/2 {
				return float64(int64(value) - int64(plaintextModulus))
			}
			return float64(value)
		}
		out := make([]complex128, slots)
		for i := range out {
			out[i] = complex(center(lanes[i]), center(lanes[rowWidth+i]))
		}
		return out, nil
	}
	a.issueKeys()
	eval := bgv.NewEvaluator(p, a.keys, scaleInvariant)
	a.eval, a.rotate = eval, eval.RotateColumnsNew
	return a
}

func (a *centeredDigitsArm) issueKeys() {
	started := time.Now()
	gen := rlwe.NewKeyGenerator(a.params)
	sk := gen.GenSecretKeyNew()
	for step := 1; step < digitsFeatures; step *= 2 {
		a.rotations = append(a.rotations, a.params.GaloisElement(step*a.queries))
	}
	a.keys = rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), gen.GenGaloisKeysNew(a.rotations, sk)...)
	a.keyIssueNS = time.Since(started).Nanoseconds()
	a.encryptor = rlwe.NewEncryptor(a.params, sk)
	a.decryptor = rlwe.NewDecryptor(a.params, sk)
}

func (a *centeredDigitsArm) prepare(t *testing.T, f centeredDigitsFixture) {
	t.Helper()
	slots := a.queries * digitsFeatures
	left, right := make([]int64, slots), make([]int64, slots)
	for pair := range digitsPairs {
		c0, c1 := 2*pair, 2*pair+1
		for i := range left {
			j := i / a.queries
			left[i], right[i] = f.Linear[c0][j], f.Linear[c1][j]
		}
		// With x/16 and score/4096, the linear weights are divided by
		// 256 and the edge weights by 16. BGV uses the raw integers.
		pt, err := a.encoder(left, right, 256, digitsInputLog+a.edgeLog)
		checkSignedCKKSError(t, err)
		a.linear[pair] = pt
		for i := range left {
			j := i / a.queries
			left[i], right[i] = f.Edge[c0][j], f.Edge[c1][j]
		}
		pt, err = a.encoder(left, right, 16, a.edgeLog)
		checkSignedCKKSError(t, err)
		a.edge[pair] = pt
		for i := range left {
			left[i], right[i] = f.Bias[c0]-f.Midpoint[c0], f.Bias[c1]-f.Midpoint[c1]
		}
		pt, err = a.encoder(left, right, digitsDenom, 2*digitsInputLog+a.edgeLog)
		checkSignedCKKSError(t, err)
		a.bias[pair] = pt
	}
}

func (a *centeredDigitsArm) encodeInput(cases []centeredDigitsCase, start int) (*rlwe.Plaintext, error) {
	values := make([]int64, a.queries*digitsFeatures)
	for i := range values {
		values[i] = cases[(start+i%a.queries)%len(cases)].Pixels[i/a.queries]
	}
	return a.encoder(values, nil, 16, digitsInputLog)
}

func (a *centeredDigitsArm) squareNeighbors(input *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	rotated, err := a.rotate(input, a.queries)
	if err != nil {
		return nil, err
	}
	delta, err := a.eval.SubNew(input, rotated)
	if err != nil {
		return nil, err
	}
	return a.eval.MulRelinNew(delta, delta)
}

func (a *centeredDigitsArm) classify(input, square *rlwe.Ciphertext) ([digitsPairs]*rlwe.Ciphertext, error) {
	var scores [digitsPairs]*rlwe.Ciphertext
	for pair := range scores {
		out, err := a.weightedPair(input, square, pair)
		if err != nil {
			return scores, err
		}
		if err = a.eval.InnerSum(out, a.queries, digitsFeatures, out); err != nil {
			return scores, err
		}
		if err = a.eval.Add(out, a.bias[pair], out); err != nil {
			return scores, err
		}
		scores[pair] = out
	}
	return scores, nil
}

func (a *centeredDigitsArm) weightedPair(input, square *rlwe.Ciphertext, pair int) (*rlwe.Ciphertext, error) {
	out, err := a.eval.MulNew(square, a.edge[pair])
	if err != nil {
		return nil, err
	}
	return out, a.eval.MulThenAdd(input, a.linear[pair], out)
}

func (a *centeredDigitsArm) checkScores(f centeredDigitsFixture, cases []centeredDigitsCase, start, pair int, ct *rlwe.Ciphertext, values []complex128) (float64, error) {
	if ct.Degree() != 1 || ct.Level() != a.params.MaxLevel() || !ct.IsNTT || !ct.IsBatched || ct.LogDimensions != a.metadata ||
		ct.Scale.Cmp(a.scale) != 0 || len(values) != a.queries*digitsFeatures {
		return 0, fmt.Errorf("invalid %s score metadata: degree=%d level=%d dimensions=%v scale=%g", a.name, ct.Degree(), ct.Level(), ct.LogDimensions, ct.Scale.Float64())
	}
	limit := 0.25
	if a.name == "bgv" {
		limit = 0
	}
	worst := 0.0
	for i, value := range values {
		j := (start + i%a.queries) % len(cases)
		for parity, coordinate := range [2]float64{real(value), imag(value)} {
			class := 2*pair + parity
			want := cases[j].Scores[class] - f.Midpoint[class]
			delta := math.Abs(coordinate - float64(want))
			if !(delta <= limit) {
				return 0, fmt.Errorf("%s case %d class %d slot %d: centered got %g want %d, error %g exceeds %g", a.name, j, class, i, coordinate, want, delta, limit)
			}
			worst = max(worst, delta)
		}
	}
	return worst, nil
}

// Diagnose the first real batch without charging trusted decryption to the
// evaluator. Return the larger of the real and imaginary coordinate errors.
func (a *centeredDigitsArm) featureError(t *testing.T, ct *rlwe.Ciphertext, reference func(int) complex128) float64 {
	t.Helper()
	values, err := a.decoder(a.decryptor.DecryptNew(ct))
	checkSignedCKKSError(t, err)
	var worst float64
	for i, value := range values {
		delta := value - reference(i)
		if math.IsNaN(real(delta)) || math.IsNaN(imag(delta)) || math.IsInf(real(delta), 0) || math.IsInf(imag(delta), 0) {
			t.Fatalf("%s feature lane %d has a nonfinite residual", a.name, i)
		}
		worst = max(worst, math.Abs(real(delta)), math.Abs(imag(delta)))
	}
	return worst
}

func (a *centeredDigitsArm) checkBoundaries(t *testing.T, f centeredDigitsFixture, pt *rlwe.Plaintext, input, square *rlwe.Ciphertext) {
	t.Helper()
	terms, err := a.weightedPair(input, square, 0)
	checkSignedCKKSError(t, err)
	pack := func(raw int64, normalization float64) complex128 {
		if a.name == "bgv" {
			return complex(float64(raw), float64(raw))
		}
		return complex(float64(raw)*normalization, 0)
	}
	inputError := a.featureError(t, input, func(i int) complex128 {
		return pack(f.Cases[i%a.queries].Pixels[i/a.queries], digitsDenom/16)
	})
	squareError := a.featureError(t, square, func(i int) complex128 {
		pixels, j := f.Cases[i%a.queries].Pixels, i/a.queries
		d := pixels[j] - pixels[(j+1)%digitsFeatures]
		return pack(d*d, digitsDenom/256)
	})
	weightedError := a.featureError(t, terms, func(i int) complex128 {
		pixels, j := f.Cases[i%a.queries].Pixels, i/a.queries
		d := pixels[j] - pixels[(j+1)%digitsFeatures]
		return complex(float64(f.Linear[0][j]*pixels[j]+f.Edge[0][j]*d*d), float64(f.Linear[1][j]*pixels[j]+f.Edge[1][j]*d*d))
	})
	t.Logf("encrypted boundary errors (x, delta^2, class-0/1 weighted terms), decoder units: %.9g %.9g %.9g", inputError, squareError, weightedError)

	// A zero-mask ciphertext traverses identical encoder and arithmetic
	// operations while contributing no encryption or switching noise.
	clear := rlwe.NewCiphertext(a.params, 1, pt.Level())
	clear.Value[0].Copy(pt.Value)
	clear.MetaData = pt.MetaData.CopyNew()
	clearSquare, err := a.squareNeighbors(clear)
	checkSignedCKKSError(t, err)
	clearScores, err := a.classify(clear, clearSquare)
	checkSignedCKKSError(t, err)
	for pair, score := range clearScores {
		clearMax := a.featureError(t, score, func(i int) complex128 {
			want, l := f.Cases[i%a.queries].Scores, 2*pair
			return complex(float64(want[l]-f.Midpoint[l]), float64(want[l+1]-f.Midpoint[l+1]))
		})
		t.Logf("zero-mask terminal error pair %d: %.9g raw units", pair, clearMax)
	}
}

func centeredDigitsBase(t *testing.T, logQ []int) ckks.Parameters {
	t.Helper()
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: logQ, LogP: []int{45}, LogDefaultScale: digitsInputLog,
	})
	checkSignedCKKSError(t, err)
	return p
}

func TestBatch040CenteredDigits(t *testing.T) {
	if os.Getenv("MOLLU_CENTERED_040_PILOT") == "" {
		t.Skip("set MOLLU_CENTERED_040_PILOT for this exploratory profile")
	}
	f, hash := loadCenteredDigits(t)
	logQ, edgeLog := []int{50, 38}, 22
	switch os.Getenv("MOLLU_CENTERED_040_PILOT") {
	case "original":
	case "balanced":
		logQ = []int{44, 44}
	case "balanced-wide-weight":
		logQ, edgeLog = []int{44, 44}, 26
	default:
		t.Fatal("unknown centered digits pilot")
	}
	base := centeredDigitsBase(t, logQ)
	for _, width := range []int{16, 32} {
		for _, name := range []string{"bgv", "ckks"} {
			t.Run(fmt.Sprintf("%s/%d", name, width), func(t *testing.T) {
				a := newCenteredDigitsArm(t, base, name, width, edgeLog)
				a.prepare(t, f)
				keyBytes := signedCKKSWireBytes(t, a.keys)
				var inputBytes, outputBytes int64
				worst, evaluated := 0.0, 0
				for _, cases := range [][]centeredDigitsCase{f.Cases, f.ExtremalCases} {
					for start := 0; start < len(cases); start += width {
						pt, err := a.encodeInput(cases, start)
						checkSignedCKKSError(t, err)
						input, err := a.encryptor.EncryptNew(pt)
						checkSignedCKKSError(t, err)
						inputBytes = signedCKKSWireBytes(t, input)
						square, err := a.squareNeighbors(input)
						checkSignedCKKSError(t, err)
						if evaluated == 0 {
							a.checkBoundaries(t, f, pt, input, square)
						}
						scores, err := a.classify(input, square)
						checkSignedCKKSError(t, err)
						outputBytes = 0
						for pair, ct := range scores {
							values, err := a.decoder(a.decryptor.DecryptNew(ct))
							checkSignedCKKSError(t, err)
							got, err := a.checkScores(f, cases, start, pair, ct, values)
							checkSignedCKKSError(t, err)
							worst = max(worst, got)
							outputBytes += signedCKKSWireBytes(t, ct)
						}
						evaluated++
					}
				}
				t.Logf("fixture=%x arm=%s width=%d n=%d q=%v p=%v xs=%v xe=%v plaintext_modulus=%v level=%d score_scale=%g galois=%v key_bytes=%d input_bytes=%d output_bytes=%d batches=%d max_error_raw=%.10g",
					hash, a.name, width, a.params.N(), a.params.Q(), a.params.P(), a.params.Xs(), a.params.Xe(), a.scale.Mod,
					a.params.MaxLevel(), a.scale.Float64(), a.rotations, keyBytes, inputBytes, outputBytes, evaluated, worst)
			})
		}
	}
}

type centeredDigitsSampleTiming struct {
	FirstCase      int     `json:"first_case"`
	OffsetNS       int64   `json:"start_offset_ns"`
	EncodeNS       int64   `json:"encode_ns"`
	EncryptNS      int64   `json:"encrypt_ns"`
	SquareNS       int64   `json:"neighbor_and_square_ns"`
	ScoreNS        int64   `json:"score_ns"`
	OnlineNS       int64   `json:"online_ns"`
	DecryptNS      int64   `json:"decrypt_ns"`
	DecodeNS       int64   `json:"decode_ns"`
	InputBytes     int64   `json:"input_bytes"`
	OutputBytes    int64   `json:"output_bytes"`
	MaximumRawDiff float64 `json:"max_raw_score_error"`
}

type centeredDigitsBlockTiming struct {
	Scheme         string                       `json:"scheme"`
	Width          int                          `json:"width"`
	KeyBlock       int                          `json:"key_block"`
	KeyIssueNS     int64                        `json:"key_issue_ns"`
	PrepareNS      int64                        `json:"prepare_ns"`
	KeyBytes       int64                        `json:"key_bytes"`
	Galois         []uint64                     `json:"galois_elements"`
	AllocatedBytes uint64                       `json:"sample_loop_allocated_bytes"`
	GCs            uint32                       `json:"sample_loop_gc_cycles"`
	Samples        []centeredDigitsSampleTiming `json:"samples"`
}

func timeCenteredDigits(t *testing.T, a *centeredDigitsArm, f centeredDigitsFixture, cases []centeredDigitsCase, first int, runStart time.Time) centeredDigitsSampleTiming {
	t.Helper()
	start := time.Now()
	pt, err := a.encodeInput(cases, first)
	encoded := time.Now()
	checkSignedCKKSError(t, err)
	ct, err := a.encryptor.EncryptNew(pt)
	encrypted := time.Now()
	checkSignedCKKSError(t, err)
	onlineStart := time.Now()
	square, err := a.squareNeighbors(ct)
	squared := time.Now()
	checkSignedCKKSError(t, err)
	out, err := a.classify(ct, square)
	onlineEnd := time.Now()
	checkSignedCKKSError(t, err)
	var clear [digitsPairs]*rlwe.Plaintext
	decryptStart := time.Now()
	for pair, score := range out {
		clear[pair] = a.decryptor.DecryptNew(score)
	}
	decrypted := time.Now()
	var decodedSlots [digitsPairs][]complex128
	for pair, score := range clear {
		decodedSlots[pair], err = a.decoder(score)
		checkSignedCKKSError(t, err)
	}
	decoded := time.Now()
	sample := centeredDigitsSampleTiming{
		FirstCase: first, OffsetNS: start.Sub(runStart).Nanoseconds(), EncodeNS: encoded.Sub(start).Nanoseconds(),
		EncryptNS: encrypted.Sub(encoded).Nanoseconds(), SquareNS: squared.Sub(onlineStart).Nanoseconds(),
		ScoreNS: onlineEnd.Sub(squared).Nanoseconds(), OnlineNS: onlineEnd.Sub(onlineStart).Nanoseconds(),
		DecryptNS: decrypted.Sub(decryptStart).Nanoseconds(), DecodeNS: decoded.Sub(decrypted).Nanoseconds(),
		InputBytes: signedCKKSWireBytes(t, ct),
	}
	for pair, score := range out {
		worst, err := a.checkScores(f, cases, first, pair, score, decodedSlots[pair])
		checkSignedCKKSError(t, err)
		sample.MaximumRawDiff = max(sample.MaximumRawDiff, worst)
		sample.OutputBytes += signedCKKSWireBytes(t, score)
	}
	return sample
}

// This opt-in experiment uses the balanced two-limb profile and a 26-bit
// CKKS edge-weight scale. It carries a 2^84 terminal scale without rescaling.
func TestBatch040CenteredDigitsTiming(t *testing.T) {
	dest := os.Getenv("MOLLU_CENTERED_040_RECEIPT")
	if dest == "" {
		t.Skip("set MOLLU_CENTERED_040_RECEIPT to an unused JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("timing requires GOMAXPROCS=1")
	}
	file, err := os.OpenFile(dest, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	checkSignedCKKSError(t, err)
	f, hash := loadCenteredDigits(t)
	const keyBlocks, warmups, samples, edgeLog = 2, 2, 4, 26
	base := centeredDigitsBase(t, []int{44, 44})
	started := time.Now()
	var observations []centeredDigitsBlockTiming
	complete := false
	defer func() {
		encoder := json.NewEncoder(file)
		encoder.SetIndent("", "  ")
		err := encoder.Encode(map[string]any{
			"schema": "mollu/batch-040-centered-digits/v1", "complete": complete, "fixture_sha256": fmt.Sprintf("%x", hash),
			"n": base.N(), "q": base.Q(), "p": base.P(), "xs": base.Xs(), "xe": base.Xe(), "bgv_t": digitsT,
			"ckks_input_logscale": digitsInputLog, "ckks_edge_logscale": edgeLog, "ckks_output_logscale": 2*digitsInputLog + edgeLog,
			"workers": 1, "gomaxprocs": runtime.GOMAXPROCS(0), "go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
			"gogc_environment": os.Getenv("GOGC"), "gomemlimit_environment": os.Getenv("GOMEMLIMIT"),
			"warmups_per_block": warmups, "timed_samples_per_block": samples, "independent_blocks_per_scheme_and_width": keyBlocks,
			"started_at": started.UTC(), "finished_at": time.Now().UTC(), "clock": "monotonic wall time in one Go test process",
			"warmup_fixture": "extremal witnesses", "timed_fixture": "held-out UCI images", "timing_eligibility": "diagnostic, no host reservation",
			"key_setup_scope":    "fresh secret, six Galois keys and relinearization key",
			"preparation_scope":  "scheme-specific parameter setup, evaluator and client contexts, and fifteen encoded public operands; excludes common profile and key setup",
			"online_scope":       "one neighbor rotate and square/relinearize, ten weighted products, five six-rotation sums and five centered bias adds",
			"decode_scope":       "decode centered score arrays in raw integer units; excludes rounding and restoring public offsets",
			"allocation_scope":   "sample loop including encryption, online, decode, gates and untimed serialization",
			"output_ciphertexts": digitsPairs, "output_level": base.MaxLevel(), "blocks": observations,
		})
		closeErr := file.Close()
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, closeErr)
	}()
	for _, width := range []int{16, 32} {
		for block := 0; block < keyBlocks; block++ {
			order := [2]string{"bgv", "ckks"}
			if block == 1 {
				order = [2]string{"ckks", "bgv"}
			}
			for _, scheme := range order {
				prep := time.Now()
				arm := newCenteredDigitsArm(t, base, scheme, width, edgeLog)
				arm.prepare(t, f)
				r := centeredDigitsBlockTiming{
					Scheme: scheme, Width: width, KeyBlock: block,
					KeyIssueNS: arm.keyIssueNS, PrepareNS: time.Since(prep).Nanoseconds() - arm.keyIssueNS,
					KeyBytes: signedCKKSWireBytes(t, arm.keys), Galois: arm.rotations,
				}
				for i := 0; i < warmups; i++ {
					timeCenteredDigits(t, arm, f, f.ExtremalCases, i*width%len(f.ExtremalCases), started)
				}
				var before, after runtime.MemStats
				runtime.ReadMemStats(&before)
				for i := 0; i < samples; i++ {
					r.Samples = append(r.Samples, timeCenteredDigits(t, arm, f, f.Cases, i*width%len(f.Cases), started))
				}
				runtime.ReadMemStats(&after)
				r.AllocatedBytes = after.TotalAlloc - before.TotalAlloc
				r.GCs = after.NumGC - before.NumGC
				observations = append(observations, r)
			}
		}
	}
	complete = true
}
