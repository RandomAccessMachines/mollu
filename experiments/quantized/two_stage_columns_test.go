package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math"
	"math/big"
	"math/bits"
	"math/cmplx"
	"os"
	"runtime"
	"slices"
	"strings"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

const columnT = 147457

type columnProfile struct {
	name                 string
	exact                bool
	standard, sparse     bool
	logQ                 []int
	q                    []uint64
	inputScaleLog        int
	inputMultiplier      int
	hiddenDrop, lastDrop int
}

var columnProfiles = []columnProfile{
	{name: "bgv-144-full", exact: true, logQ: []int{48, 48, 48}},
	{name: "bgv-144-drop-one", exact: true, logQ: []int{48, 48, 48}, lastDrop: 1},
	{name: "bgv-144-drop-two", exact: true, logQ: []int{48, 48, 48}, lastDrop: 2},
	{name: "bgv-116-full", exact: true, logQ: []int{58, 58}},
	{name: "bgv-116-drop", exact: true, logQ: []int{58, 58}, lastDrop: 1},
	{name: "bgv-108-drop", exact: true, logQ: []int{54, 54}, lastDrop: 1},
	{name: "bgv-100-drop", exact: true, logQ: []int{50, 50}, lastDrop: 1},
	{name: "ci-116-s23", logQ: []int{58, 58}, inputScaleLog: 23},
	{name: "ci-116-s24", logQ: []int{58, 58}, inputScaleLog: 24},
	{name: "ci-116-s25", logQ: []int{58, 58}, inputScaleLog: 25},
	{name: "ci-116-s25-drop", logQ: []int{58, 58}, inputScaleLog: 25, lastDrop: 1},
	{name: "ci-144-s30-drop-one", logQ: []int{48, 48, 48}, inputScaleLog: 30, lastDrop: 1},
	{name: "ci-144-s30-drop-two", logQ: []int{60, 32, 52}, inputScaleLog: 30, lastDrop: 2},
	{name: "ci-108-s23-sparse", logQ: []int{54, 54}, inputScaleLog: 23, sparse: true},
	{name: "ci-116-s24-sparse", logQ: []int{58, 58}, inputScaleLog: 24, sparse: true},
	{name: "ci-116-s25-sparse", logQ: []int{58, 58}, inputScaleLog: 25, sparse: true},
	{name: "ci-116-s26-sparse", logQ: []int{58, 58}, inputScaleLog: 26, sparse: true},
	{name: "ci-116-s25-drop-sparse", logQ: []int{58, 58}, inputScaleLog: 25, lastDrop: 1, sparse: true},
	{name: "ci-144-s30-drop-one-sparse", logQ: []int{48, 48, 48}, inputScaleLog: 30, lastDrop: 1, sparse: true},
	{name: "ci-144-s32-drop-two-sparse", logQ: []int{60, 32, 52}, inputScaleLog: 32, lastDrop: 2, sparse: true},
	{name: "ci-128-s38-early-sparse", logQ: []int{60, 26, 42}, inputScaleLog: 38, hiddenDrop: 1, lastDrop: 1, sparse: true},
	{name: "std-144-s30-drop-one-sparse", logQ: []int{48, 48, 48}, inputScaleLog: 30, lastDrop: 1, sparse: true, standard: true},
	{name: "std-144-s32-sparse", logQ: []int{48, 48, 48}, inputScaleLog: 32, sparse: true, standard: true},
	{name: "std-116-s25-sparse", logQ: []int{58, 58}, inputScaleLog: 25, sparse: true, standard: true},
	{name: "std-116-s25-drop-sparse", logQ: []int{58, 58}, inputScaleLog: 25, lastDrop: 1, sparse: true, standard: true},
	{name: "std-116-s25p58-drop-sparse", logQ: []int{58, 58}, inputScaleLog: 24, inputMultiplier: 3, lastDrop: 1, sparse: true, standard: true},
	{name: "std-116-s25p32-drop-sparse", logQ: []int{58, 58}, inputScaleLog: 23, inputMultiplier: 5, lastDrop: 1, sparse: true, standard: true},
	{name: "ci-116-s25p32-drop-sparse", logQ: []int{58, 58}, inputScaleLog: 23, inputMultiplier: 5, lastDrop: 1, sparse: true},
	{name: "bgv-108-drop-sparse", exact: true, logQ: []int{54, 54}, lastDrop: 1, sparse: true},
	{name: "bgv-116-drop-sparse", exact: true, logQ: []int{58, 58}, lastDrop: 1, sparse: true},
	{name: "bgv-144-drop-one-sparse", exact: true, logQ: []int{48, 48, 48}, lastDrop: 1, sparse: true},
	{name: "bgv-144-drop-two-sparse", exact: true, logQ: []int{48, 48, 48}, lastDrop: 2, sparse: true},
	{
		name: "std-124-prefix-early-sparse", q: []uint64{18014398508400641, 18014398510661633, 65537},
		inputScaleLog: 30, hiddenDrop: 1, sparse: true, standard: true,
	},
	{name: "std-120-s25p58-drop-sparse", logQ: []int{60, 60}, inputScaleLog: 24, inputMultiplier: 3, lastDrop: 1, sparse: true, standard: true},
	{name: "ci-120-s25p58-drop-sparse", logQ: []int{60, 60}, inputScaleLog: 24, inputMultiplier: 3, lastDrop: 1, sparse: true},
}

type columnCodec struct {
	p          *rlwe.Parameters
	encode     func([]int64, *rlwe.Plaintext) error
	decode     func(*rlwe.Plaintext, []complex128) error
	newPlain   func(int) *rlwe.Plaintext
	inputScale rlwe.Scale
	tensor     uint64
	slotCount  int
}

func newColumnCodec(t *testing.T, profile columnProfile, logN, width int) columnCodec {
	t.Helper()
	if profile.exact {
		return newColumnBGVCodec(t, profile, logN, width)
	}
	ringType := ring.ConjugateInvariant
	if profile.standard {
		ringType = ring.Standard
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: logN, LogNthRoot: logN + 2, LogQ: profile.logQ, Q: profile.q,
		LogDefaultScale: profile.inputScaleLog, RingType: ringType,
	})
	checkSignedCKKSError(t, err)
	ecd := ckks.NewEncoder(p)
	scale := p.DefaultScale()
	if profile.inputMultiplier != 0 {
		scale = scale.Mul(rlwe.NewScale(profile.inputMultiplier))
	}
	words := make([]float64, p.MaxSlots())
	return columnCodec{
		p: p.GetRLWEParameters(), inputScale: scale, tensor: 1, slotCount: p.MaxSlots(),
		newPlain: func(level int) *rlwe.Plaintext { return ckks.NewPlaintext(p, level) },
		encode: func(values []int64, pt *rlwe.Plaintext) error {
			for j, value := range values {
				words[j] = float64(value)
			}
			return ecd.Encode(words[:len(values)], pt)
		},
		decode: func(pt *rlwe.Plaintext, out []complex128) error { return ecd.Decode(pt, out) },
	}
}

// columnWord applies a signed integer to an ordinary-NTT limb.
// Unit weights keep the primitive add/sub path and avoid vector multiplication.
type columnWord struct {
	unit int64
	mont ring.RNSScalar
}

func newColumnWord(r *ring.Ring, x *big.Int) columnWord {
	if x.IsInt64() && (x.Int64() == 1 || x.Int64() == -1) {
		return columnWord{unit: x.Int64()}
	}
	s := r.NewRNSScalarFromBigint(x)
	r.MFormRNSScalar(s, s)
	return columnWord{mont: s}
}

func (w columnWord) add(r *ring.Ring, src, dst ring.Poly) {
	switch w.unit {
	case 1:
		r.Add(src, dst, dst)
	case -1:
		r.Sub(dst, src, dst)
	default:
		for k, sub := range r.SubRings[:r.Level()+1] {
			sub.MulScalarMontgomeryThenAdd(src.Coeffs[k], w.mont[k], dst.Coeffs[k])
		}
	}
}

func scaledColumnInteger(w int64, scale rlwe.Scale) *big.Int {
	if scale.Mod != nil {
		normalized := new(big.Int).Mul(big.NewInt(w), scale.BigInt())
		normalized.Mod(normalized, scale.Mod)
		if new(big.Int).Lsh(new(big.Int).Set(normalized), 1).Cmp(scale.Mod) > 0 {
			normalized.Sub(normalized, scale.Mod)
		}
		return normalized
	}
	absolute := new(big.Int).Abs(big.NewInt(w))
	x := new(big.Float).SetPrec(rlwe.ScalePrecision).SetInt(absolute)
	x.Mul(x, &scale.Value)
	x.Add(x, big.NewFloat(0.5))
	z, _ := x.Int(nil)
	if w < 0 {
		z.Neg(z)
	}
	return z
}

type columnTerm struct {
	target int
	weight columnWord
}

type columnLayer struct {
	ringQ             *ring.Ring
	linear, square    [][]columnTerm
	bias              []ring.RNSScalar
	scale, finalScale rlwe.Scale
	tensor            ring.RNSScalar
	drop, degree      int
	differences       bool
	diff, squared     *rlwe.Ciphertext
	mont              []ring.Poly
	product, rounded  ring.Poly
	params            *rlwe.Parameters
}

func prepareColumnLayer(codec columnCodec, layer twoStageLayer, qweights [][]int64, centers []int64,
	level, degree, drop int, inputScale rlwe.Scale, differences bool) *columnLayer {
	p, r := codec.p, codec.p.RingQ().AtLevel(level)
	a := &columnLayer{
		params: p, ringQ: r, scale: inputScale.Mul(inputScale), drop: drop, degree: degree, differences: differences,
		linear: make([][]columnTerm, len(layer.Linear[0])), square: make([][]columnTerm, len(layer.Linear[0])),
		bias: make([]ring.RNSScalar, len(layer.Bias)), tensor: r.NewRNSScalarFromUInt64(codec.tensor),
		squared: rlwe.NewCiphertext(p, 2*degree, level), mont: make([]ring.Poly, degree+1), product: r.NewPoly(),
	}
	a.finalScale = a.scale
	if drop != 0 {
		a.rounded = r.NewPoly()
	}
	for i := range drop {
		a.finalScale = a.finalScale.Div(p.NewScale(r.SubRings[level-i].Modulus))
	}
	if differences {
		a.diff = rlwe.NewCiphertext(p, degree, level)
	}
	r.MFormRNSScalar(a.tensor, a.tensor)
	r.MFormRNSScalar(a.tensor, a.tensor)
	for i := range a.mont {
		a.mont[i] = r.NewPoly()
	}
	for target, bias := range layer.Bias {
		value := scaledColumnInteger(bias-centers[target], a.scale)
		a.bias[target] = r.NewRNSScalarFromBigint(value)
		if codec.tensor != 1 {
			// Encode the scaled constant at T^{-1} modulo each prime.
			for k, sub := range r.SubRings[:level+1] {
				q := new(big.Int).SetUint64(sub.Modulus)
				inv := new(big.Int).ModInverse(big.NewInt(columnT), q)
				a.bias[target][k] = new(big.Int).Mod(new(big.Int).Mul(value, inv), q).Uint64()
			}
		}
		for src, w := range layer.Linear[target] {
			if w != 0 {
				v := scaledColumnInteger(w, inputScale)
				a.linear[src] = append(a.linear[src], columnTerm{target, newColumnWord(r, v)})
			}
		}
		for src, w := range qweights[target] {
			if w != 0 {
				a.square[src] = append(a.square[src], columnTerm{target, newColumnWord(r, big.NewInt(w))})
			}
		}
	}
	return a
}

func (a *columnLayer) tensorSquare(input *rlwe.Ciphertext, output *rlwe.Ciphertext) {
	r := a.ringQ
	// Multiplication by T*R² followed by Montgomery reduction leaves T*x*R.
	// A second Montgomery product against an ordinary-NTT word yields T*x*y.
	for i := range input.Value {
		r.MulRNSScalarMontgomery(input.Value[i], a.tensor, a.mont[i])
	}
	for k, dst := range output.Value {
		first := max(0, k-a.degree)
		for i := first; i <= min(a.degree, k/2); i++ {
			j := k - i
			term := a.product
			if i == first {
				term = dst
			}
			r.MulCoeffsMontgomery(a.mont[i], input.Value[j], term)
			if i != j {
				r.Add(term, term, term)
			}
			if i != first {
				r.Add(dst, term, dst)
			}
		}
	}
	*output.MetaData = *input.MetaData
	output.Scale = a.scale
}

func (a *columnLayer) compute(input []*rlwe.Ciphertext) ([]*rlwe.Ciphertext, error) {
	r := a.ringQ
	if len(input) != len(a.linear) {
		return nil, fmt.Errorf("input columns %d, want %d", len(input), len(a.linear))
	}
	for _, ct := range input {
		if !ct.IsNTT || ct.IsMontgomery || !ct.IsBatched || ct.Level() != r.Level() ||
			ct.Degree() != a.degree || !ct.Scale.Equal(input[0].Scale) || ct.LogDimensions != input[0].LogDimensions {
			return nil, fmt.Errorf("unexpected scalar input representation")
		}
	}
	output := make([]*rlwe.Ciphertext, len(a.bias))
	for j := range output {
		ct := rlwe.NewCiphertext(a.params, 2*a.degree, r.Level())
		*ct.MetaData = *input[0].MetaData
		ct.Scale = a.finalScale
		for k, limbs := range ct.Value[0].Coeffs {
			word := a.bias[j][k]
			for i := range limbs {
				limbs[i] = word
			}
		}
		output[j] = ct
	}
	for j, ct := range input {
		for _, term := range a.linear[j] {
			for d, src := range ct.Value {
				term.weight.add(r, src, output[term.target].Value[d])
			}
		}
		if len(a.square[j]) == 0 {
			continue
		}
		squareInput := ct
		if a.differences {
			next := input[(j+1)%len(input)]
			for d := range ct.Value {
				r.Sub(ct.Value[d], next.Value[d], a.diff.Value[d])
			}
			*a.diff.MetaData = *ct.MetaData
			squareInput = a.diff
		}
		a.tensorSquare(squareInput, a.squared)
		for _, term := range a.square[j] {
			for d, src := range a.squared.Value {
				term.weight.add(r, src, output[term.target].Value[d])
			}
		}
	}
	if a.drop != 0 {
		for _, ct := range output {
			for _, poly := range ct.Value {
				r.DivRoundByLastModulusManyNTT(a.drop, poly, a.rounded, poly)
			}
			ct.Resize(ct.Degree(), r.Level()-a.drop)
		}
	}
	return output, nil
}

type columnPlan struct {
	profile       columnProfile
	codec         columnCodec
	encryptor     *rlwe.Encryptor
	decryptor     *rlwe.Decryptor
	first, second *columnLayer
	centers       []int64
	transport     *columnTransport
}

type columnJointReceipt struct {
	Head   twoStageLayer
	Source struct {
		FileHash string `json:"file_sha256"`
	}
	Envelope struct {
		Centers []int64
		Modulus uint64 `json:"plaintext_modulus"`
		Radius  uint64 `json:"output_radius"`
	}
}

func newColumnPlan(t *testing.T, model twoStageModel, profile columnProfile, logN, width int) *columnPlan {
	t.Helper()
	codec := newColumnCodec(t, profile, logN, width)
	p := codec.p
	if p.MaxLevel() < profile.hiddenDrop+profile.lastDrop || p.PCount() != 0 {
		t.Fatal("unsupported keyless column profile")
	}
	sk := rlwe.NewKeyGenerator(p).GenSecretKeyNew()
	a := &columnPlan{profile: profile, codec: codec,
		encryptor: rlwe.NewEncryptor(p, sk), decryptor: rlwe.NewDecryptor(p, sk),
		centers: model.OutputEnvelope.Centers}
	if profile.exact {
		var joint columnJointReceipt
		raw, err := os.ReadFile("../../benchmarks/batch-046-joint-output-basis.json")
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.Unmarshal(raw, &joint))
		if joint.Source.FileHash != fmt.Sprintf("%x", model.sourceHash) || joint.Envelope.Modulus != columnT ||
			joint.Envelope.Radius > columnT/2 || len(joint.Envelope.Centers) != 10 ||
			len(joint.Head.Bias) != 10 || len(joint.Head.Linear) != 10 || len(joint.Head.Square) != 10 {
			t.Fatal("joint basis is incompatible with the exact column plan")
		}
		model.Model.Second, a.centers = joint.Head, joint.Envelope.Centers
	}
	first, second := model.Model.First, model.Model.Second
	a.first = prepareColumnLayer(codec, first, first.Edge, first.Centers,
		p.MaxLevel(), 1, profile.hiddenDrop, codec.inputScale, true)
	a.second = prepareColumnLayer(codec, second, second.Square, a.centers,
		p.MaxLevel()-profile.hiddenDrop, 2, profile.lastDrop, a.first.finalScale, false)
	return a
}

func (a *columnPlan) encryptCases(t *testing.T, cases []twoStageCase) []*rlwe.Ciphertext {
	t.Helper()
	if len(cases) > a.codec.slotCount || len(cases) == 0 {
		t.Fatal("invalid query count in scalar packing")
	}
	features := make([][]int64, len(cases))
	for i, point := range cases {
		features[i] = point.Features()
	}
	words := make([]int64, len(cases))
	plain := a.inputPlain(len(cases))
	input := make([]*rlwe.Ciphertext, 64)
	for j := range input {
		for i, feature := range features {
			words[i] = feature[j]
		}
		checkSignedCKKSError(t, a.codec.encode(words, plain))
		var err error
		input[j], err = a.encryptor.EncryptNew(plain)
		checkSignedCKKSError(t, err)
	}
	return input
}

func (a *columnPlan) inputPlain(width int) *rlwe.Plaintext {
	plain := a.codec.newPlain(a.codec.p.MaxLevel())
	plain.Scale = a.codec.inputScale
	if a.profile.sparse && !a.profile.exact {
		plain.LogDimensions.Cols = bits.Len(uint(width - 1))
	}
	return plain
}

type columnResult struct {
	Passed       bool             `json:"passed"`
	Failure      string           `json:"failure,omitempty"`
	HiddenError  float64          `json:"maximum_hidden_raw_error"`
	OutputError  float64          `json:"maximum_output_raw_error"`
	EncodeNS     int64            `json:"layout_encode_encrypt_ns"`
	RequestPack  int64            `json:"request_pack_ns,omitempty"`
	RequestOpen  int64            `json:"request_unpack_ns,omitempty"`
	FirstNS      int64            `json:"first_stage_ns"`
	SecondNS     int64            `json:"second_stage_ns"`
	ReplyPack    int64            `json:"response_pack_ns,omitempty"`
	ReplyOpen    int64            `json:"response_unpack_ns,omitempty"`
	ReleaseNS    int64            `json:"decrypt_decode_release_ns"`
	CompleteNS   int64            `json:"complete_ns"`
	RequestBytes int              `json:"request_serialized_bytes"`
	ReplyBytes   int              `json:"response_serialized_bytes"`
	Chunks       []twoStageTiming `json:"packed_chunk_checks,omitempty"`
}

func (a *columnPlan) decodeColumns(t *testing.T, columns []*rlwe.Ciphertext, width, level, degree int, scale rlwe.Scale) [][]complex128 {
	t.Helper()
	decoded := make([][]complex128, len(columns))
	slots := a.codec.slotCount
	if a.profile.sparse && !a.profile.exact {
		slots = 1 << bits.Len(uint(width-1))
	}
	for j, col := range columns {
		if col.Level() != level || col.Degree() != degree || !col.Scale.Equal(scale) || col.IsMontgomery ||
			!col.IsNTT || !col.IsBatched || 1<<col.LogSlots() != slots {
			t.Fatal("unexpected output geometry in scalar plan")
		}
		decoded[j] = make([]complex128, width)
		pt := a.decryptor.DecryptNew(col)
		checkSignedCKKSError(t, a.codec.decode(pt, decoded[j]))
	}
	return decoded
}

func (a *columnPlan) sample(t *testing.T, cases []twoStageCase) columnResult {
	t.Helper()
	start := time.Now()
	input := a.encryptCases(t, cases)
	encoded := time.Now()
	result := columnResult{}
	serverStart := encoded
	if a.transport != nil {
		var packed time.Time
		input, result.RequestBytes, packed, serverStart = a.transport.request.transfer(t, input)
		result.RequestPack = packed.Sub(encoded).Nanoseconds()
		result.RequestOpen = serverStart.Sub(packed).Nanoseconds()
	}
	hidden, err := a.first.compute(input)
	checkSignedCKKSError(t, err)
	first := time.Now()
	output, err := a.second.compute(hidden)
	checkSignedCKKSError(t, err)
	second := time.Now()
	clientStart := second
	if a.transport != nil {
		var packed time.Time
		output, result.ReplyBytes, packed, clientStart = a.transport.reply.transfer(t, output)
		result.ReplyPack = packed.Sub(second).Nanoseconds()
		result.ReplyOpen = clientStart.Sub(packed).Nanoseconds()
	}
	decoded := a.decodeColumns(t, output, len(cases), a.second.ringQ.Level()-a.second.drop, 4, a.second.finalScale)
	for i, point := range cases {
		var known complex128
		for j, want := range point.Scores {
			actual := decoded[j][i] + complex(float64(a.centers[j]), 0)
			if j == 9 && a.profile.exact {
				actual -= known
			}
			known += actual
			delta := cmplx.Abs(actual - complex(float64(want), 0))
			if math.IsNaN(delta) || math.IsInf(delta, 0) {
				result.Failure = "nonfinite final word"
			} else {
				result.OutputError = max(result.OutputError, delta)
			}
			if result.Failure == "" && math.Round(real(actual)) != float64(want) {
				result.Failure = "incorrect final rounding"
			}
		}
	}
	released := time.Now()
	result.EncodeNS = encoded.Sub(start).Nanoseconds()
	result.FirstNS = first.Sub(serverStart).Nanoseconds()
	result.SecondNS = second.Sub(first).Nanoseconds()
	result.ReleaseNS = released.Sub(clientStart).Nanoseconds()
	result.CompleteNS = released.Sub(start).Nanoseconds()
	decoded = a.decodeColumns(t, hidden, len(cases), a.first.ringQ.Level()-a.first.drop, 2, a.first.finalScale)
	for i, point := range cases {
		for j, want := range point.Hidden {
			delta := cmplx.Abs(decoded[j][i] - complex(float64(want), 0))
			if math.IsNaN(delta) || math.IsInf(delta, 0) {
				result.Failure = "nonfinite hidden word"
			} else {
				result.HiddenError = max(result.HiddenError, delta)
			}
		}
	}
	limit := 0.25
	if a.profile.exact {
		limit = 0
	}
	if result.Failure == "" && (result.HiddenError > limit || result.OutputError > limit) {
		result.Failure = "hidden or final accuracy gate"
	}
	result.Passed = result.Failure == ""
	if a.transport == nil {
		for _, ct := range input {
			result.RequestBytes += ct.BinarySize()
		}
		for _, ct := range output {
			result.ReplyBytes += ct.BinarySize()
		}
	}
	return result
}

func columnProfileByName(t *testing.T, name string) columnProfile {
	t.Helper()
	i := slices.IndexFunc(columnProfiles, func(x columnProfile) bool { return name == x.name })
	if i == -1 {
		t.Fatalf("unknown column profile %q", name)
	}
	return columnProfiles[i]
}

func columnExactCase(model twoStageModel, pixel []int64) twoStageCase {
	c := twoStageCase{Pixels: pixel, Hidden: make([]int64, 10), Scores: make([]int64, 10)}
	x := c.Features()
	first, second := model.Model.First, model.Model.Second
	for i := range c.Hidden {
		value := first.Bias[i] - first.Centers[i]
		for j, word := range x {
			delta := word - x[(j+1)%64]
			value += first.Linear[i][j]*word + first.Edge[i][j]*delta*delta
		}
		c.Hidden[i] = value
	}
	for i := range c.Scores {
		value := second.Bias[i]
		for j, z := range c.Hidden {
			value += second.Linear[i][j]*z + second.Square[i][j]*z*z
		}
		c.Scores[i] = value
	}
	return c
}

type columnFixture struct {
	Schema    string
	ModelHash string `json:"model_file_sha256"`
	Alphabet  string `json:"pixel_alphabet"`
	Cohorts   []struct {
		Name       string
		Start      int `json:"start_index"`
		Stop       int `json:"stop_index_exclusive"`
		Pixels     []string
		Labels     string
		RawHash    string `json:"raw_records_sha256"`
		HiddenHash string `json:"hidden_sha256"`
		ScoresHash string `json:"scores_sha256"`
	}
}

func loadColumnFixture(t *testing.T, m twoStageModel) (pilot, confirmation []twoStageCase, hash string) {
	t.Helper()
	raw, err := os.ReadFile("../../benchmarks/batch-047-columns-fixture.json")
	checkSignedCKKSError(t, err)
	var receipt columnFixture
	checkSignedCKKSError(t, json.Unmarshal(raw, &receipt))
	if receipt.Schema != "mollu/batch-047/columns-fixture/v1" || receipt.ModelHash != fmt.Sprintf("%x", m.sourceHash) ||
		receipt.Alphabet != "0123456789abcdefg" || len(receipt.Cohorts) != 2 {
		t.Fatal("column fixture does not match its frozen model and layout")
	}
	tags := []string{"pilot", "confirmation"}
	ranges := []int{96, 608, 1632}
	dest := []*[]twoStageCase{&pilot, &confirmation}
	for j, cohort := range receipt.Cohorts {
		if cohort.Name != tags[j] || cohort.Start != ranges[j] || cohort.Stop != ranges[j+1] ||
			len(cohort.Pixels) != cohort.Stop-cohort.Start || len(cohort.Labels) != len(cohort.Pixels) {
			t.Fatal("invalid cohort geometry")
		}
		digest := func(rows [][]int64) string {
			encoded, err := json.Marshal(rows)
			checkSignedCKKSError(t, err)
			return fmt.Sprintf("%x", sha256.Sum256(encoded))
		}
		pixels := make([][]int64, len(cohort.Pixels))
		hidden, scores := make([][]int64, len(pixels)), make([][]int64, len(pixels))
		for i, words := range cohort.Pixels {
			if len(words) != 64 || cohort.Labels[i] < '0' || cohort.Labels[i] > '9' {
				t.Fatal("malformed archived row")
			}
			pixel := make([]int64, len(words), len(words)+1)
			for k := range words {
				index := strings.IndexByte(receipt.Alphabet, words[k])
				if index < 0 {
					t.Fatal("invalid pixel code")
				}
				pixel[k] = int64(index)
			}
			point := columnExactCase(m, pixel)
			*dest[j] = append(*dest[j], point)
			pixels[i] = append(pixel, int64(cohort.Labels[i]-'0'))
			hidden[i], scores[i] = point.Hidden, point.Scores
		}
		if digest(pixels) != cohort.RawHash || digest(hidden) != cohort.HiddenHash || digest(scores) != cohort.ScoresHash {
			t.Fatalf("exact cohort replay failed for %s", cohort.Name)
		}
	}
	return pilot, confirmation, fmt.Sprintf("%x", sha256.Sum256(raw))
}

func TestBatch047ScalarColumnsSmall(t *testing.T) {
	model, _ := loadTwoStageModel(t)
	loadColumnFixture(t, model)
	for _, name := range []string{"bgv-144-drop-one", "ci-144-s30-drop-one", "bgv-108-drop-sparse", "std-144-s30-drop-one-sparse"} {
		t.Run(name, func(t *testing.T) {
			plan := newColumnPlan(t, model, columnProfileByName(t, name), 9, 16)
			result := plan.sample(t, model.Fixture.Extrema[:16])
			if !result.Passed {
				t.Fatalf("degree-four column gate: %+v", result)
			}
		})
	}
}

func columnMeasure(t *testing.T, model twoStageModel, cases []twoStageCase, width, block int, setup time.Duration,
	sample func([]twoStageCase) columnResult) map[string]any {
	t.Helper()
	if width <= 0 || len(cases)%width != 0 {
		t.Fatal("nonintegral column batch")
	}
	warm := make([]twoStageCase, width)
	for i := range warm {
		warm[i] = model.Fixture.Extrema[(i+block)%len(model.Fixture.Extrema)]
	}
	warmup := sample(warm)
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	cpu := coefficientDigitsProcessNS(t)
	observed := make([]columnResult, 0, len(cases)/width)
	passed := warmup.Passed
	for j := 0; j < len(cases); j += width {
		x := sample(cases[j : j+width])
		observed = append(observed, x)
		passed = passed && x.Passed
	}
	cpu = coefficientDigitsProcessNS(t) - cpu
	runtime.ReadMemStats(&after)
	return map[string]any{
		"key_block": block, "queries": width,
		"accuracy_gate": passed, "warmup": warmup, "observations": observed,
		"setup_ns": setup.Nanoseconds(), "observation_loop_process_cpu_ns": cpu,
		"observation_loop_alloc_bytes": after.TotalAlloc - before.TotalAlloc,
	}
}

func columnReceiptBlock(t *testing.T, a *columnPlan, model twoStageModel, cases []twoStageCase,
	width, block int, setup time.Duration) map[string]any {
	observed := columnMeasure(t, model, cases, width, block, setup,
		func(batch []twoStageCase) columnResult { return a.sample(t, batch) })
	p := a.codec.p
	observed["profile"], observed["degree"], observed["ring_type"] = a.profile.name, p.N(), p.RingType().String()
	observed["q"], observed["p"], observed["t"] = p.Q(), p.P(), p.DefaultScale().Mod
	observed["secret_sampler"], observed["error_sampler"] = p.Xs(), p.Xe()
	observed["input_log_scale"], observed["hidden_drop"], observed["output_drop"] = a.profile.inputScaleLog, a.profile.hiddenDrop, a.profile.lastDrop
	observed["evaluation_bank_bytes"], observed["slots"] = 0, a.codec.slotCount
	observed["input_scale"] = a.codec.inputScale.Float64()
	if a.profile.sparse && !a.profile.exact {
		observed["slots"] = 1 << bits.Len(uint(width-1))
	}
	observed["output_degree"], observed["output_level"] = 4, a.second.ringQ.Level()-a.second.drop
	observed["input_ciphertexts"], observed["output_ciphertexts"] = 64, 10
	return observed
}

func TestBatch047ScalarColumnsPilot(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_047_PILOT")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_047_PILOT to a new JSON path")
	}
	model, _ := loadTwoStageModel(t)
	pilot, _, hash := loadColumnFixture(t, model)
	profiles := columnProfiles
	if selected := os.Getenv("MOLLU_COLUMNS_047_ONLY"); selected != "" {
		profiles = nil
		for _, name := range strings.Split(selected, ",") {
			profiles = append(profiles, columnProfileByName(t, name))
		}
	}
	var observed []map[string]any
	for _, p := range profiles {
		for block := range 2 {
			start := time.Now()
			plan := newColumnPlan(t, model, p, 13, 512)
			observed = append(observed, columnReceiptBlock(t, plan, model, pilot, 512, block, time.Since(start)))
		}
	}
	columnReceipt(t, path, model, hash, "pilot", observed)
}

func columnReceipt(t *testing.T, path string, model twoStageModel, hash, cohort string, observed []map[string]any) {
	t.Helper()
	coefficientDigitsReceipt(t, path, map[string]any{
		"schema": "mollu/batch-047/columns/v1", "cohort": cohort, "fixture_sha256": hash,
		"model_sha256": fmt.Sprintf("%x", model.sourceHash), "observations": observed,
		"complete_scope":     "public quantization through rounded returned logits; excludes setup, hidden check and network",
		"online_scope":       "both server layers",
		"entropy":            "fresh independent symmetric key and masks per block and arm",
		"timing_eligibility": "diagnostic", "go_version": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc_environment": os.Getenv("GOGC"),
	})
}

type columnPackedControl struct {
	name, profile string
	parts, chunk  int
}

var columnPackedControls = []columnPackedControl{
	{"packed-ci-206-m4", "ci-ckks-206-split-rotation", 4, 32},
	{"packed-ci-213-split-m4", "ci-ckks-213-split-rotation", 4, 32},
	{"packed-ci-213-wide-m4", "ci-ckks-213-wide-hidden", 4, 32},
	{"packed-ci-206-m2", "ci-ckks-206-split-rotation", 2, 16},
}

func packedColumnBlock(t *testing.T, c columnPackedControl, model twoStageModel, cases []twoStageCase, block int) map[string]any {
	t.Helper()
	index := slices.IndexFunc(twoStageCKKSProfiles, func(p twoStageProfile) bool { return p.name == c.profile })
	if index < 0 {
		t.Fatal("unknown packed column control")
	}
	profile := twoStageCKKSProfiles[index]
	layout, feasible := makeTwoStageLayout(profile, c.parts, c.chunk)
	if !feasible || layout.features < twoStageHiddenPad {
		t.Fatal("packed control cannot store the ten output classes")
	}
	start := time.Now()
	plan := newTwoStagePlan(t, model, profile, layout)
	setup := time.Since(start)
	observed := columnMeasure(t, model, cases, 512, block, setup, func(batch []twoStageCase) columnResult {
		if len(batch)%c.chunk != 0 {
			t.Fatal("nonintegral packed request")
		}
		out := columnResult{Passed: true, Chunks: make([]twoStageTiming, 0, len(batch)/c.chunk)}
		for i := 0; i < len(batch); i += c.chunk {
			one := plan.sample(t, model, batch[i:i+c.chunk])
			out.Chunks = append(out.Chunks, one)
			out.HiddenError = max(out.HiddenError, one.HiddenError)
			out.OutputError = max(out.OutputError, one.OutputError)
			out.EncodeNS += one.LayoutEncodeNS + one.InputEncryptNS
			out.FirstNS += one.FirstNS
			out.SecondNS += one.SecondNS
			out.ReleaseNS += one.DecryptNS + one.DecodeNS
			out.CompleteNS += one.CompleteNS
			out.RequestBytes += int(one.InputBytes)
			out.ReplyBytes += int(one.OutputBytes)
			if !one.Pass && out.Failure == "" {
				out.Failure = fmt.Sprintf("chunk %d: %s", i/c.chunk, one.Failure)
			}
			out.Passed = out.Passed && one.Pass
		}
		return out
	})
	p := plan.backend.params
	observed["profile"], observed["degree"], observed["ring_type"] = c.name, p.N(), p.RingType().String()
	observed["q"], observed["p"], observed["t"] = p.Q(), p.P(), nil
	observed["input_log_scale"], observed["hidden_drop"], observed["output_drop"] = profile.inputLog, 1, 1
	observed["evaluation_bank_bytes"] = plan.backend.bank.BinarySize()
	observed["slots"], observed["output_degree"], observed["output_level"] = profile.degree, 1, plan.outputLevel
	observed["input_ciphertexts"], observed["output_ciphertexts"] = 512/c.chunk*c.parts, 512/c.chunk
	observed["packed_queries"], observed["feature_sets"], observed["rotation_offsets"] = c.chunk, c.parts, plan.offsets
	observed["first_rotation_digit_bits"] = profile.firstRotationDigitBits
	return observed
}

func TestBatch047PackedControlPilot(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_047_PACKED_PILOT")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_047_PACKED_PILOT to a new JSON path")
	}
	model, _ := loadTwoStageModel(t)
	pilot, _, hash := loadColumnFixture(t, model)
	var observations []map[string]any
	for _, p := range columnPackedControls {
		for block := range 2 {
			observations = append(observations, packedColumnBlock(t, p, model, pilot, block))
		}
	}
	columnReceipt(t, path, model, hash, "packed-pilot", observations)
}

func TestBatch047ScalarColumnsConfirm(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_047_CONFIRM")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_047_CONFIRM to a new JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("paired timing requires GOMAXPROCS=1")
	}
	names := strings.Split(os.Getenv("MOLLU_COLUMNS_047_COMPARE"), ",")
	orders := [][]int{{0, 1}, {1, 0}, {1, 0}, {0, 1}}
	if len(names) == 3 {
		orders = [][]int{{0, 1, 2}, {2, 1, 0}, {1, 2, 0}, {0, 2, 1}}
	}
	if len(names) == 4 {
		orders = [][]int{{0, 1, 3, 2}, {1, 2, 0, 3}, {2, 3, 1, 0}, {3, 0, 2, 1}}
	}
	if len(names) != len(orders[0]) {
		t.Fatal("provide two, three or four distinct screened profile names")
	}
	for i, name := range names {
		if slices.Contains(names[:i], name) {
			t.Fatal("duplicate confirmation profile")
		}
	}
	model, _ := loadTwoStageModel(t)
	_, confirmation, hash := loadColumnFixture(t, model)
	cohort := "confirmation"
	if slices.Equal(names, []string{"bgv-108-drop-sparse", "std-124-prefix-early-sparse", "ci-128-s38-early-sparse"}) {
		cohort = "prefix-followup"
	}
	if slices.Equal(names, []string{"bgv-108-drop-sparse", "std-120-s25p58-drop-sparse", "ci-120-s25p58-drop-sparse"}) {
		cohort = "equal-footprint-followup"
	}
	var observations []map[string]any
	passed := true
	for block, order := range orders {
		for position, i := range order {
			name := names[i]
			var result map[string]any
			if packed := slices.IndexFunc(columnPackedControls, func(p columnPackedControl) bool { return name == p.name }); packed >= 0 {
				result = packedColumnBlock(t, columnPackedControls[packed], model, confirmation, block)
			} else {
				begin := time.Now()
				plan := newColumnPlan(t, model, columnProfileByName(t, name), 13, 512)
				result = columnReceiptBlock(t, plan, model, confirmation, 512, block, time.Since(begin))
			}
			result["order_position"] = position
			passed = passed && result["accuracy_gate"].(bool)
			observations = append(observations, result)
		}
	}
	columnReceipt(t, path, model, hash, cohort, observations)
	if !passed {
		t.Fatal("one or more fresh accuracy gates failed; raw receipt preserved")
	}
}

func TestBatch047UniformSquaringWindow(t *testing.T) {
	path := os.Getenv("MOLLU_COLUMNS_047_WINDOW")
	if path == "" {
		t.Skip("set MOLLU_COLUMNS_047_WINDOW to a new JSON path")
	}
	model, _ := loadTwoStageModel(t)
	names := []string{"bgv-116-drop-sparse", "std-116-s25-drop-sparse"}
	extrema := []int{1, 19}
	want := []int64{-15999, 95662}
	var observed []map[string]any
	for _, name := range names {
		plan := newColumnPlan(t, model, columnProfileByName(t, name), 13, 512)
		brokenWindow := false
		for i, index := range extrema {
			point := model.Fixture.Extrema[index]
			if point.Scores[9] != want[i] {
				t.Fatal("constant fixture no longer realizes the frozen output gap")
			}
			repeated := make([]twoStageCase, 512)
			for j := range repeated {
				repeated[j] = point
			}
			result := plan.sample(t, repeated)
			if plan.profile.exact && !result.Passed {
				t.Fatalf("constant BGV regression: %+v", result)
			}
			brokenWindow = brokenWindow || !result.Passed && result.OutputError > 32000
			observed = append(observed, map[string]any{
				"profile": name, "extremum": index, "repeated_queries": len(repeated), "expected_score_9": want[i],
				"q": plan.codec.p.Q(), "p": plan.codec.p.P(), "observation": result,
			})
		}
		if !plan.profile.exact && !brokenWindow {
			t.Fatal("observed standard CKKS failed to reproduce the wrapping witness")
		}
	}
	columnReceipt(t, path, model, "", "uniform-window-witness", observed)
}
