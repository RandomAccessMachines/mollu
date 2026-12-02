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
	"slices"
	"strconv"
	"strings"
	"testing"
	"time"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const twoStageHiddenPad = 16

type twoStageLayer struct {
	Bias, Centers        []int64
	Linear, Edge, Square [][]int64
}

type twoStageCase struct {
	Pixels, Symbols, Hidden, Scores []int64
}

type twoStageModel struct {
	sourceHash [32]byte
	Model      struct {
		First, Second twoStageLayer
		Quantizer     struct {
			Alphabet int `json:"alphabet_max"`
		}
	}
	Fixture struct {
		HeldOut []twoStageCase `json:"held_out_cases"`
		Extrema []twoStageCase `json:"hidden_extremal_cases"`
	}
	OutputEnvelope struct{ Centers []int64 } `json:"output_envelope"`
}

func loadTwoStageModel(t *testing.T) (twoStageModel, [32]byte) {
	t.Helper()
	raw, err := os.ReadFile("../../benchmarks/batch-046-learned-two-stage-model.json")
	checkSignedCKKSError(t, err)
	var m twoStageModel
	checkSignedCKKSError(t, json.Unmarshal(raw, &m))
	if m.Model.Quantizer.Alphabet != 3 || len(m.Fixture.HeldOut) != 64 || len(m.Fixture.Extrema) != 20 ||
		len(m.Model.First.Bias) != 10 || len(m.Model.First.Centers) != 10 || len(m.OutputEnvelope.Centers) != 10 ||
		len(m.Model.First.Linear) != 10 || len(m.Model.First.Edge) != 10 || len(m.Model.Second.Bias) != 10 ||
		len(m.Model.Second.Linear) != 10 || len(m.Model.Second.Square) != 10 {
		t.Fatal("unexpected learned fixture shape")
	}
	verifyTwoStageCases(t, m, m.Fixture.HeldOut)
	verifyTwoStageCases(t, m, m.Fixture.Extrema)
	m.sourceHash = sha256.Sum256(raw)
	return m, m.sourceHash
}

func verifyTwoStageCases(t *testing.T, m twoStageModel, cases []twoStageCase) {
	t.Helper()
	for caseIndex, point := range cases {
		features := point.Features()
		if len(features) != 64 || len(point.Hidden) != 10 || len(point.Scores) != 10 {
			t.Fatal("incorrect case shape")
		}
		for i := range point.Hidden {
			first := m.Model.First
			if len(first.Linear[i]) != 64 || len(first.Edge[i]) != 64 || first.Edge[i][coefficientDigitsAnchor-1] != 0 ||
				len(m.Model.Second.Linear[i]) != 10 || len(m.Model.Second.Square[i]) != 10 {
				t.Fatal("unexpected trained weight array")
			}
			hidden, final := first.Bias[i]-first.Centers[i], m.Model.Second.Bias[i]
			for j, x := range features {
				if x < 0 || x > 3 {
					t.Fatal("symbol outside public quantizer range")
				}
				delta := x - features[(j+1)%64]
				hidden += first.Linear[i][j]*x + first.Edge[i][j]*delta*delta
			}
			for j, z := range point.Hidden {
				final += m.Model.Second.Linear[i][j]*z + m.Model.Second.Square[i][j]*z*z
			}
			if hidden != point.Hidden[i] || final != point.Scores[i] {
				t.Fatalf("case %d does not reproduce the training receipt", caseIndex)
			}
		}
	}
}

func TestBatch046ExactModelFixtures(t *testing.T) {
	loadTwoStageModel(t)
}

func (c twoStageCase) Features() []int64 {
	if len(c.Symbols) != 0 {
		return c.Symbols
	}
	values := make([]int64, len(c.Pixels))
	for i, pixel := range c.Pixels {
		values[i] = (3*pixel + 8) / 16
	}
	return values
}

type twoStageProfile struct {
	degree                                  int
	logQ, logP                              []int
	inputLog, firstWeightLog, lastWeightLog int
	firstRotationDigitBits                  int
	firstRotationSplitCount                 int
	rescaleFirst, rescaleLast, invariant    bool
	jointOutput                             bool
	plaintextMod                            uint64
	name                                    string
}

type twoStageEvaluator interface {
	MulNew(*rlwe.Ciphertext, rlwe.Operand) (*rlwe.Ciphertext, error)
	Add(*rlwe.Ciphertext, rlwe.Operand, *rlwe.Ciphertext) error
	RelinearizeNew(*rlwe.Ciphertext) (*rlwe.Ciphertext, error)
	Rescale(*rlwe.Ciphertext, *rlwe.Ciphertext) error
}

type twoStageBackend struct {
	params                              *rlwe.Parameters
	bank                                *rlwe.MemEvaluationKeySet
	encoder                             func([]int64, int, rlwe.Scale) (*rlwe.Plaintext, error)
	decoder                             func(*rlwe.Plaintext) ([]float64, error)
	evaluator                           twoStageEvaluator
	rotate                              func(*rlwe.Ciphertext, int) (*rlwe.Ciphertext, error)
	rescale                             func(*rlwe.Ciphertext, *rlwe.Ciphertext) error
	encryptor                           *rlwe.Encryptor
	decryptor                           *rlwe.Decryptor
	squareScale, postRescale            func(rlwe.Scale, int) rlwe.Scale
	rowWidth, rows                      int
	inputScale, firstWeight, lastWeight rlwe.Scale
}

var twoStageBGVProfiles = []twoStageProfile{
	{name: "bgv-104-one-prime", degree: 4096, logQ: []int{60}, logP: []int{44}, plaintextMod: 188417, invariant: true},
	{name: "bgv-106-two-prime", degree: 4096, logQ: []int{35, 34}, logP: []int{37}, plaintextMod: 188417, invariant: true},
	{name: "bgv-128-small-plain", degree: 8192, logQ: []int{46, 46}, logP: []int{36}, plaintextMod: 188417, invariant: true},
	{name: "bgv-164-full-plain", degree: 8192, logQ: []int{56, 56}, logP: []int{52}, plaintextMod: 557057, invariant: true},
	{name: "bgv-164-small-plain", degree: 8192, logQ: []int{56, 56}, logP: []int{52}, plaintextMod: 188417, invariant: true},
	{name: "bgv-200-three-primes", degree: 8192, logQ: []int{52, 52, 52}, logP: []int{44}, plaintextMod: 188417, invariant: true},
	{name: "bgv-211-standard", degree: 8192, logQ: []int{55, 55, 55}, logP: []int{46}, plaintextMod: 188417},
	{name: "bgv-104-first-drop", degree: 4096, logQ: []int{39, 28}, logP: []int{37}, plaintextMod: 188417, invariant: true, rescaleFirst: true},
	{name: "bgv-164-first-drop", degree: 8192, logQ: []int{56, 56}, logP: []int{52}, plaintextMod: 188417, invariant: true, rescaleFirst: true},
	{name: "bgv-145-two-drops", degree: 8192, logQ: []int{36, 36, 36}, logP: []int{37}, plaintextMod: 188417, invariant: true, rescaleFirst: true, rescaleLast: true},
	{name: "bgv-170-two-drops", degree: 8192, logQ: []int{44, 44, 44}, logP: []int{38}, plaintextMod: 188417, invariant: true, rescaleFirst: true, rescaleLast: true},
	{name: "bgv-200-two-drops", degree: 8192, logQ: []int{52, 52, 52}, logP: []int{44}, plaintextMod: 188417, invariant: true, rescaleFirst: true, rescaleLast: true},
	{name: "bgv-200-standard-two-drops", degree: 8192, logQ: []int{52, 52, 52}, logP: []int{44}, plaintextMod: 188417, rescaleFirst: true, rescaleLast: true},
	{name: "bgv-211-standard-two-drops", degree: 8192, logQ: []int{55, 55, 55}, logP: []int{46}, plaintextMod: 188417, rescaleFirst: true, rescaleLast: true},
	{name: "bgv-172-joint-final-drop", degree: 8192, logQ: []int{60, 60}, logP: []int{52}, plaintextMod: 147457, invariant: true, rescaleLast: true, jointOutput: true},
	{name: "bgv-172-joint-first-drop", degree: 8192, logQ: []int{60, 60}, logP: []int{52}, plaintextMod: 147457, invariant: true, rescaleFirst: true, jointOutput: true},
	{name: "bgv-172-original-final-drop", degree: 8192, logQ: []int{60, 60}, logP: []int{52}, plaintextMod: 188417, invariant: true, rescaleLast: true},
	{name: "bgv-170-joint-two-drops", degree: 8192, logQ: []int{44, 44, 44}, logP: []int{38}, plaintextMod: 147457, invariant: true, rescaleFirst: true, rescaleLast: true, jointOutput: true},
	{name: "bgv-188-joint-standard", degree: 8192, logQ: []int{48, 48, 48}, logP: []int{44}, plaintextMod: 147457, rescaleFirst: true, rescaleLast: true, jointOutput: true},
	{name: "bgv-200-joint-standard", degree: 8192, logQ: []int{52, 52, 52}, logP: []int{44}, plaintextMod: 147457, rescaleFirst: true, rescaleLast: true, jointOutput: true},
	{name: "bgv-211-joint-standard", degree: 8192, logQ: []int{55, 55, 55}, logP: []int{46}, plaintextMod: 147457, rescaleFirst: true, rescaleLast: true, jointOutput: true},
	{name: "bgv-206-joint-matched-moduli", degree: 8192, logQ: []int{56, 56, 52}, logP: []int{42}, plaintextMod: 147457, rescaleFirst: true, rescaleLast: true, jointOutput: true},
}

func newTwoStageBGV(t *testing.T, profile twoStageProfile, offsets []int) *twoStageBackend {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: bits.TrailingZeros(uint(profile.degree)), LogNthRoot: 15,
		LogQ: profile.logQ, LogP: profile.logP, PlaintextModulus: profile.plaintextMod})
	checkSignedCKKSError(t, err)
	encoder := bgv.NewEncoder(p)
	keygen := rlwe.NewKeyGenerator(p)
	sk := keygen.GenSecretKeyNew()
	featureLevel, outputLevel := p.MaxLevel(), p.MaxLevel()
	if profile.rescaleFirst {
		featureLevel--
		outputLevel--
	}
	if profile.rescaleLast {
		outputLevel--
	}
	keys := make([]*rlwe.GaloisKey, len(offsets))
	for i, offset := range offsets {
		level := featureLevel
		if i >= len(offsets)-4 {
			level = outputLevel
		}
		keys[i] = keygen.GenGaloisKeyNew(p.GaloisElement(offset), sk, rlwe.EvaluationKeyParameters{LevelQ: &level})
	}
	bank := rlwe.NewMemEvaluationKeySet(keygen.GenRelinearizationKeyNew(sk), keys...)
	eval := bgv.NewEvaluator(p, bank, profile.invariant)
	standardRescaler := *eval
	standardRescaler.ScaleInvariant = false
	inputScale := p.DefaultScale()
	modulus := new(big.Int).SetUint64(profile.plaintextMod)
	if profile.invariant {
		negativeQ := new(big.Int).Neg(p.RingQ().ModulusAtLevel[p.MaxLevel()])
		inputScale = p.NewScale(negativeQ.Mod(negativeQ, modulus))
	}
	inverses := make([]*big.Int, p.MaxLevel()+1)
	for level := range inverses {
		inverses[level] = new(big.Int).ModInverse(modulus, p.RingQ().ModulusAtLevel[level])
		if inverses[level] == nil {
			t.Fatal("plaintext modulus must be a unit in Q")
		}
	}
	a := &twoStageBackend{params: p.GetRLWEParameters(), bank: bank, evaluator: eval, rotate: eval.RotateColumnsNew,
		encryptor: rlwe.NewEncryptor(p, sk), decryptor: rlwe.NewDecryptor(p, sk), rowWidth: p.MaxDimensions().Cols, rows: 2,
		inputScale: inputScale, firstWeight: p.DefaultScale(), lastWeight: p.DefaultScale(), rescale: standardRescaler.Rescale,
		postRescale: func(s rlwe.Scale, level int) rlwe.Scale { return s.Div(p.NewScale(p.Q()[level])) }}
	a.encoder = func(values []int64, level int, scale rlwe.Scale) (*rlwe.Plaintext, error) {
		pt, plain := bgv.NewPlaintext(p, level), p.RingT().NewPoly()
		pt.Scale = scale
		if err := encoder.EncodeRingT(values, scale, plain); err != nil {
			return nil, err
		}
		qRing := p.RingQ().AtLevel(level)
		words, gap := make([]int64, p.N()), p.N()/p.RingT().N()
		for i, coeff := range plain.Coeffs[0] {
			words[i*gap] = int64(coeff)
			if coeff > profile.plaintextMod/2 {
				words[i*gap] -= int64(profile.plaintextMod)
			}
		}
		if err := coefficientDigitsEmbed(qRing, words, pt.Value); err != nil {
			return nil, err
		}
		qRing.MulScalarBigint(pt.Value, inverses[level], pt.Value)
		qRing.NTT(pt.Value, pt.Value)
		return pt, nil
	}
	a.decoder = func(pt *rlwe.Plaintext) ([]float64, error) {
		residues := make([]uint64, p.MaxSlots())
		if err := encoder.Decode(pt, residues); err != nil {
			return nil, err
		}
		out := make([]float64, len(residues))
		for i, value := range residues {
			centered := int64(value)
			if value > profile.plaintextMod/2 {
				centered -= int64(profile.plaintextMod)
			}
			out[i] = float64(centered)
		}
		return out, nil
	}
	a.squareScale = func(s rlwe.Scale, level int) rlwe.Scale {
		if profile.invariant {
			return bgv.MulScaleInvariant(p, s, s, level)
		}
		return s.Mul(s)
	}
	return a
}

type twoStageLayout struct {
	parts, features, queries, lanes, rows, rowWidth int
}

func makeTwoStageLayout(p twoStageProfile, parts, queries int) (twoStageLayout, bool) {
	rows, rowWidth := 1, p.degree
	if p.plaintextMod != 0 {
		rows = 2
		rowWidth = min(p.degree, 1<<(bits.TrailingZeros64(p.plaintextMod-1)-1)) / 2
	}
	l := twoStageLayout{parts, 64 / parts, queries, max(1, queries/rows), rows, rowWidth}
	period := l.features * twoStageHiddenPad * l.lanes
	return l, period <= l.rowWidth && l.rowWidth%period == 0
}

func (l twoStageLayout) values(fn func(feature, hidden, query int) int64) []int64 {
	values := make([]int64, l.rows*l.rowWidth)
	for i := range values {
		row, pos := i/l.rowWidth, i%l.rowWidth
		stamp := pos / l.lanes
		values[i] = fn((stamp/twoStageHiddenPad)%l.features, stamp%twoStageHiddenPad, (row*l.lanes+pos%l.lanes)%l.queries)
	}
	return values
}

func (l twoStageLayout) rotations() []int {
	size := bits.TrailingZeros(uint(l.features))
	offsets := make([]int, 0, size+4)
	for i := range size {
		offsets = append(offsets, (1<<i)*twoStageHiddenPad*l.lanes)
	}
	for i := range 4 {
		offsets = append(offsets, (1<<i)*l.lanes)
	}
	return offsets
}

func (l twoStageLayout) index(query, feature, hidden int) int {
	return (query/l.lanes)*l.rowWidth + (feature*twoStageHiddenPad+hidden)*l.lanes + query%l.lanes
}

type twoStageMasks struct{ linear, square *rlwe.Plaintext }

type twoStagePlan struct {
	profile                  twoStageProfile
	backend                  *twoStageBackend
	layout                   twoStageLayout
	first                    []twoStageMasks
	second                   twoStageMasks
	hiddenBias, outputBias   *rlwe.Plaintext
	offsets                  []int
	hiddenLevel, outputLevel int
	outputCenters            []int64
}

func newTwoStagePlan(t *testing.T, m twoStageModel, p twoStageProfile, l twoStageLayout) *twoStagePlan {
	t.Helper()
	a := &twoStagePlan{profile: p, layout: l, offsets: l.rotations()}
	a.outputCenters = m.OutputEnvelope.Centers
	if p.jointOutput {
		var joint struct {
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
		raw, err := os.ReadFile("../../benchmarks/batch-046-joint-output-basis.json")
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, json.Unmarshal(raw, &joint))
		if joint.Source.FileHash != fmt.Sprintf("%x", m.sourceHash) || joint.Envelope.Modulus != p.plaintextMod ||
			joint.Envelope.Radius > p.plaintextMod/2 || len(joint.Envelope.Centers) != 10 || len(joint.Head.Bias) != 10 ||
			len(joint.Head.Linear) != 10 || len(joint.Head.Square) != 10 {
			t.Fatal("joint basis receipt does not match the plaintext modulus and trained head")
		}
		m.Model.Second, a.outputCenters = joint.Head, joint.Envelope.Centers
	}
	if p.plaintextMod != 0 {
		a.backend = newTwoStageBGV(t, p, a.offsets)
	} else {
		a.backend = newTwoStageCKKS(t, p, a.offsets)
	}
	b := a.backend
	if l.rows != b.rows || l.rowWidth != b.rowWidth {
		t.Fatal("declared and realized packing disagree")
	}
	prepare := func(level int, inScale, plainScale rlwe.Scale, linear, square []int64) (twoStageMasks, rlwe.Scale) {
		tensorScale := b.squareScale(inScale, level).Mul(plainScale)
		linearPt, err := b.encoder(linear, level, tensorScale.Div(inScale))
		checkSignedCKKSError(t, err)
		squarePt, err := b.encoder(square, level, plainScale)
		checkSignedCKKSError(t, err)
		return twoStageMasks{linearPt, squarePt}, tensorScale
	}
	maxLevel := b.params.MaxLevel()
	var intermediate rlwe.Scale
	for part := range l.parts {
		linear := l.values(func(f, h, _ int) int64 {
			if h >= 10 {
				return 0
			}
			i := part*l.features + f
			start, sign := i+1, int64(-1)
			if i == 63 {
				start, sign = 0, 1
			}
			var sum int64
			for k := start; k < 64; k++ {
				sum += m.Model.First.Linear[h][(coefficientDigitsAnchor+k)%64]
			}
			return sign * sum
		})
		square := l.values(func(f, h, _ int) int64 {
			if h >= 10 {
				return 0
			}
			return m.Model.First.Edge[h][(coefficientDigitsAnchor+part*l.features+f)%64]
		})
		pair, scale := prepare(maxLevel, b.inputScale, b.firstWeight, linear, square)
		a.first, intermediate = append(a.first, pair), scale
	}
	a.hiddenLevel = maxLevel
	if p.rescaleFirst {
		intermediate = b.postRescale(intermediate, a.hiddenLevel)
		a.hiddenLevel--
	}
	hiddenBias, err := b.encoder(l.values(func(_, h, _ int) int64 {
		if h >= 10 {
			return 0
		}
		return m.Model.First.Bias[h] - m.Model.First.Centers[h]
	}), a.hiddenLevel, intermediate)
	checkSignedCKKSError(t, err)
	a.hiddenBias = hiddenBias
	secondWeights := func(weights [][]int64) []int64 {
		return l.values(func(f, h, _ int) int64 {
			class := f % twoStageHiddenPad
			if class >= 10 || h >= 10 {
				return 0
			}
			return weights[class][h]
		})
	}
	var final rlwe.Scale
	a.second, final = prepare(a.hiddenLevel, intermediate, b.lastWeight, secondWeights(m.Model.Second.Linear), secondWeights(m.Model.Second.Square))
	a.outputLevel = a.hiddenLevel
	if p.rescaleLast {
		final = b.postRescale(final, a.outputLevel)
		a.outputLevel--
	}
	a.outputBias, err = b.encoder(l.values(func(f, _, _ int) int64 {
		class := f % twoStageHiddenPad
		if class >= 10 {
			return 0
		}
		return m.Model.Second.Bias[class] - a.outputCenters[class]
	}), a.outputLevel, final)
	checkSignedCKKSError(t, err)
	return a
}

func (a *twoStagePlan) weighted(input *rlwe.Ciphertext, w twoStageMasks) (*rlwe.Ciphertext, error) {
	eval := a.backend.evaluator
	square, err := eval.MulNew(input, input)
	if err != nil {
		return nil, err
	}
	quadratic, err := eval.MulNew(square, w.square)
	if err != nil {
		return nil, err
	}
	linear, err := eval.MulNew(input, w.linear)
	if err != nil {
		return nil, err
	}
	return quadratic, eval.Add(quadratic, linear, quadratic)
}

func (a *twoStagePlan) finish(input *rlwe.Ciphertext, rescale bool, rotations []int, bias *rlwe.Plaintext) (*rlwe.Ciphertext, error) {
	eval := a.backend.evaluator
	value, err := eval.RelinearizeNew(input)
	if err != nil {
		return nil, err
	}
	if rescale {
		apply := a.backend.rescale
		if apply == nil {
			apply = eval.Rescale
		}
		if err := apply(value, value); err != nil {
			return nil, err
		}
	}
	for _, offset := range rotations {
		shifted, err := a.backend.rotate(value, offset)
		if err != nil {
			return nil, err
		}
		if err := eval.Add(value, shifted, value); err != nil {
			return nil, err
		}
	}
	return value, eval.Add(value, bias, value)
}

func (a *twoStagePlan) firstLayer(inputs []*rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	var sum *rlwe.Ciphertext
	for i, value := range inputs {
		weighted, err := a.weighted(value, a.first[i])
		if err != nil {
			return nil, err
		}
		if sum == nil {
			sum = weighted
		} else if err := a.backend.evaluator.Add(sum, weighted, sum); err != nil {
			return nil, err
		}
	}
	return a.finish(sum, a.profile.rescaleFirst, a.offsets[:len(a.offsets)-4], a.hiddenBias)
}

func (a *twoStagePlan) secondLayer(hidden *rlwe.Ciphertext) (*rlwe.Ciphertext, error) {
	value, err := a.weighted(hidden, a.second)
	if err != nil {
		return nil, err
	}
	return a.finish(value, a.profile.rescaleLast, a.offsets[len(a.offsets)-4:], a.outputBias)
}

type twoStageTiming struct {
	LayoutEncodeNS int64   `json:"layout_encode_ns"`
	InputEncryptNS int64   `json:"input_encrypt_ns"`
	FirstNS        int64   `json:"first_stage_ns"`
	SecondNS       int64   `json:"second_stage_ns"`
	DecryptNS      int64   `json:"decrypt_ns"`
	DecodeNS       int64   `json:"decode_release_ns"`
	CompleteNS     int64   `json:"complete_ns"`
	HiddenError    float64 `json:"maximum_hidden_raw_error"`
	OutputError    float64 `json:"maximum_output_raw_error"`
	InputBytes     int64   `json:"input_serialized_bytes"`
	OutputBytes    int64   `json:"output_serialized_bytes"`
	Pass           bool    `json:"passed"`
	Failure        string  `json:"failure,omitempty"`
}

func (a *twoStagePlan) sample(t *testing.T, m twoStageModel, cases []twoStageCase) twoStageTiming {
	t.Helper()
	var result twoStageTiming
	b, l := a.backend, a.layout
	if len(cases) != l.queries {
		t.Fatal("query count does not match layout")
	}
	start := time.Now()
	features := make([][]int64, len(cases))
	for i, point := range cases {
		pixels := point.Features()
		features[i] = make([]int64, 64)
		for j := range 63 {
			k := (coefficientDigitsAnchor + j) % 64
			features[i][j] = pixels[k] - pixels[(k+1)%64]
		}
		features[i][63] = pixels[coefficientDigitsAnchor]
	}
	plaintexts := make([]*rlwe.Plaintext, l.parts)
	for part := range plaintexts {
		values := l.values(func(f, _, j int) int64 { return features[j][part*l.features+f] })
		var err error
		plaintexts[part], err = b.encoder(values, b.params.MaxLevel(), b.inputScale)
		checkSignedCKKSError(t, err)
	}
	encoded := time.Now()
	inputs := make([]*rlwe.Ciphertext, l.parts)
	for part, plain := range plaintexts {
		var err error
		inputs[part], err = b.encryptor.EncryptNew(plain)
		checkSignedCKKSError(t, err)
	}
	encrypted := time.Now()
	hidden, err := a.firstLayer(inputs)
	firstDone := time.Now()
	if err != nil {
		result.Failure = "first stage: " + err.Error()
		return result
	}
	out, err := a.secondLayer(hidden)
	secondDone := time.Now()
	if err != nil {
		result.Failure = "second stage: " + err.Error()
		return result
	}
	pt := b.decryptor.DecryptNew(out)
	decrypted := time.Now()
	decoded, err := b.decoder(pt)
	checkSignedCKKSError(t, err)
	rounded := true
	for j, point := range cases {
		var known float64
		for class, want := range point.Scores {
			actual := decoded[l.index(j, class, 0)] + float64(a.outputCenters[class])
			if a.profile.jointOutput && class == 9 {
				actual -= known
			}
			known += actual
			rounded = rounded && math.Round(actual) == float64(want)
			result.OutputError = max(result.OutputError, math.Abs(actual-float64(want)))
		}
	}
	released := time.Now()
	result.LayoutEncodeNS, result.InputEncryptNS = encoded.Sub(start).Nanoseconds(), encrypted.Sub(encoded).Nanoseconds()
	result.FirstNS, result.SecondNS = firstDone.Sub(encrypted).Nanoseconds(), secondDone.Sub(firstDone).Nanoseconds()
	result.DecryptNS, result.DecodeNS = decrypted.Sub(secondDone).Nanoseconds(), released.Sub(decrypted).Nanoseconds()
	result.CompleteNS = released.Sub(start).Nanoseconds()
	hiddenDecoded, err := b.decoder(b.decryptor.DecryptNew(hidden))
	checkSignedCKKSError(t, err)
	for j, point := range cases {
		for f := range l.features {
			for h := range twoStageHiddenPad {
				var want int64
				if h < 10 {
					want = point.Hidden[h]
				}
				result.HiddenError = max(result.HiddenError, math.Abs(hiddenDecoded[l.index(j, f, h)]-float64(want)))
			}
		}
	}
	limit := 0.25
	if a.profile.plaintextMod != 0 {
		limit = 0
	}
	if math.IsNaN(result.HiddenError) || math.IsNaN(result.OutputError) || math.IsInf(result.HiddenError, 0) || math.IsInf(result.OutputError, 0) {
		result.Failure = "nonfinite decoded error"
		result.HiddenError, result.OutputError = 0, 0
	} else if hidden.Level() != a.hiddenLevel || out.Level() != a.outputLevel || hidden.Degree() != 1 || out.Degree() != 1 {
		result.Failure = "wrong retained ciphertext geometry"
	} else if result.HiddenError > limit {
		result.Failure = "hidden gate"
	} else if result.OutputError > limit || !rounded {
		result.Failure = "final gate"
	} else {
		result.Pass = true
	}
	for _, input := range inputs {
		result.InputBytes += signedCKKSWireBytes(t, input)
	}
	result.OutputBytes = signedCKKSWireBytes(t, out)
	return result
}

func TestBatch046TwoStageScreen(t *testing.T) {
	path := os.Getenv("MOLLU_TWO_STAGE_046_SCREEN")
	if path == "" {
		t.Skip("set MOLLU_TWO_STAGE_046_SCREEN to an unused JSON path")
	}
	m, modelHash := loadTwoStageModel(t)
	fixtures := append(append([]twoStageCase{}, m.Fixture.HeldOut[:24]...), m.Fixture.Extrema...)
	only := strings.Split(os.Getenv("MOLLU_TWO_STAGE_046_ONLY"), ",")
	parts := 1
	if raw := os.Getenv("MOLLU_TWO_STAGE_046_PARTS"); raw != "" {
		var err error
		parts, err = strconv.Atoi(raw)
		checkSignedCKKSError(t, err)
		if !slices.Contains([]int{1, 2, 4}, parts) {
			t.Fatal("unsupported feature-set count")
		}
	}
	var records []map[string]any
	for _, p := range append(slices.Clone(twoStageBGVProfiles), twoStageCKKSProfiles...) {
		if only[0] != "" && !slices.Contains(only, p.name) {
			continue
		}
		layout, feasible := makeTwoStageLayout(p, parts, 1)
		if !feasible {
			t.Fatal("invalid screening layout")
		}
		plan := newTwoStagePlan(t, m, p, layout)
		worstHidden, worstOutput := 0.0, 0.0
		var failed []map[string]any
		for i, point := range fixtures {
			s := plan.sample(t, m, []twoStageCase{point})
			worstHidden, worstOutput = max(worstHidden, s.HiddenError), max(worstOutput, s.OutputError)
			if !s.Pass {
				failed = append(failed, map[string]any{"case_index": i, "failure": s.Failure})
				if s.Failure != "hidden gate" && s.Failure != "final gate" {
					break
				}
			}
		}
		bp := plan.backend.params
		qBits := 0.0
		for _, prime := range append(slices.Clone(bp.Q()), bp.P()...) {
			qBits += math.Log2(float64(prime))
		}
		records = append(records, map[string]any{
			"name": p.name, "degree": p.degree, "q": bp.Q(), "p": bp.P(), "log2_qp": qBits,
			"plaintext_modulus": p.plaintextMod, "scale_invariant_tensor": p.invariant, "joint_output": p.jointOutput,
			"first_rotation_digit_bits":  p.firstRotationDigitBits,
			"first_rotation_split_count": p.firstRotationSplitCount,
			"hidden_level":               plan.hiddenLevel, "output_level": plan.outputLevel, "input_log_scale": p.inputLog,
			"maximum_hidden_raw_error": worstHidden, "maximum_output_raw_error": worstOutput, "failed": failed,
			"key_bank_bytes": signedCKKSWireBytes(t, plan.backend.bank), "pass": len(failed) == 0,
		})
	}
	if len(records) == 0 {
		t.Fatal("no requested profiles were screened")
	}
	coefficientDigitsReceipt(t, path, map[string]any{"schema": "mollu/batch-046-two-stage-screen/v1", "model_sha256": fmt.Sprintf("%x", modelHash),
		"profiles": records, "fixture_scope": "24 held-out plus 20 hidden extrema", "goos": runtime.GOOS, "goarch": runtime.GOARCH,
		"go_version": runtime.Version(), "feature_sets": parts})
}

func TestBatch046TwoStageTiming(t *testing.T) {
	path := os.Getenv("MOLLU_TWO_STAGE_046_TIMING")
	if path == "" {
		t.Skip("set MOLLU_TWO_STAGE_046_TIMING to an unused JSON path")
	}
	if runtime.GOMAXPROCS(0) != 1 {
		t.Fatal("timing requires GOMAXPROCS=1")
	}
	names := strings.Split(os.Getenv("MOLLU_TWO_STAGE_046_COMPARE"), ",")
	if len(names) != 2 {
		t.Fatal("specify exactly one screened BGV and one CI-CKKS profile")
	}
	var compare [2]twoStageProfile
	for i, candidates := range [][]twoStageProfile{twoStageBGVProfiles, twoStageCKKSProfiles} {
		found := slices.IndexFunc(candidates, func(p twoStageProfile) bool { return p.name == names[i] })
		if found < 0 {
			t.Fatalf("requested profile %q was not found", names[i])
		}
		compare[i] = candidates[found]
	}
	m, modelHash := loadTwoStageModel(t)
	var observations, excluded []map[string]any
	var freshCases []twoStageCase
	var freshHash string
	if os.Getenv("MOLLU_TWO_STAGE_046_FRESH_HOLDOUT") == "1" {
		if os.Getenv("MOLLU_TWO_STAGE_046_ONLY_QUERIES") != "8" || os.Getenv("MOLLU_TWO_STAGE_046_ONLY_PARTS") != "1" ||
			names[0] != "bgv-211-joint-standard" || names[1] != "ci-ckks-206-split-rotation" {
			t.Fatal("the fresh replay has a fixed width, feature geometry and profile pair")
		}
		data, err := os.ReadFile("../../benchmarks/batch-046-fresh-holdout.json")
		checkSignedCKKSError(t, err)
		var fresh struct {
			Cases     []twoStageCase
			ModelHash string `json:"model_file_sha256"`
		}
		checkSignedCKKSError(t, json.Unmarshal(data, &fresh))
		if fresh.ModelHash != fmt.Sprintf("%x", modelHash) || len(fresh.Cases) != 32 {
			t.Fatal("fresh holdout does not match the frozen trained model")
		}
		verifyTwoStageCases(t, m, fresh.Cases)
		freshCases, freshHash = fresh.Cases, fmt.Sprintf("%x", sha256.Sum256(data))
	}
	for _, width := range []int{1, 8} {
		if wantWidth := os.Getenv("MOLLU_TWO_STAGE_046_ONLY_QUERIES"); wantWidth != "" && wantWidth != strconv.Itoa(width) {
			continue
		}
		cases := m.Fixture.HeldOut[24:32]
		if width == 8 {
			cases = m.Fixture.HeldOut[32:64]
			if freshCases != nil {
				cases = freshCases
			}
		}
		for _, parts := range []int{1, 2, 4} {
			if wantParts := os.Getenv("MOLLU_TWO_STAGE_046_ONLY_PARTS"); wantParts != "" && wantParts != strconv.Itoa(parts) {
				continue
			}
			layouts := make([]twoStageLayout, 2)
			feasible := make([]bool, 2)
			for i, p := range compare {
				layouts[i], feasible[i] = makeTwoStageLayout(p, parts, width)
				if !feasible[i] {
					excluded = append(excluded, map[string]any{"profile": p.name, "feature_sets": parts, "queries": width, "reason": "slot capacity"})
				}
			}
			for block := range 4 {
				order := []int{0, 1}
				if block == 1 || block == 2 {
					order = []int{1, 0}
				}
				for _, i := range order {
					if !feasible[i] {
						continue
					}
					p := compare[i]
					prepare := time.Now()
					plan := newTwoStagePlan(t, m, p, layouts[i])
					setup := time.Since(prepare).Nanoseconds()
					warmCases := make([]twoStageCase, width)
					for k := range warmCases {
						warmCases[k] = m.Fixture.Extrema[(block*width+k)%len(m.Fixture.Extrema)]
					}
					warm := plan.sample(t, m, warmCases)
					eligible := warm.Pass
					var before, after runtime.MemStats
					runtime.ReadMemStats(&before)
					cpu := coefficientDigitsProcessNS(t)
					samples := make([]twoStageTiming, 0, len(cases)/width)
					for start := 0; start < len(cases); start += width {
						sample := plan.sample(t, m, cases[start:start+width])
						eligible = eligible && sample.Pass
						samples = append(samples, sample)
					}
					cpu = coefficientDigitsProcessNS(t) - cpu
					runtime.ReadMemStats(&after)
					observations = append(observations, map[string]any{
						"profile": p.name, "degree": p.degree, "feature_sets": parts, "queries": width, "key_block": block,
						"q": plan.backend.params.Q(), "p": plan.backend.params.P(), "t": p.plaintextMod,
						"first_rotation_digit_bits":  p.firstRotationDigitBits,
						"first_rotation_split_count": p.firstRotationSplitCount,
						"first_level":                plan.hiddenLevel, "output_level": plan.outputLevel, "rotations": plan.offsets,
						"setup_ns": setup, "key_bank_bytes": signedCKKSWireBytes(t, plan.backend.bank),
						"sample_loop_process_cpu_ns": cpu, "sample_loop_alloc_bytes": after.TotalAlloc - before.TotalAlloc,
						"accuracy_gate": eligible, "warmup": warm, "samples": samples,
					})
				}
			}
		}
	}
	if len(observations) == 0 {
		t.Fatal("no selected width and geometry could be evaluated")
	}
	coefficientDigitsReceipt(t, path, map[string]any{"schema": "mollu/batch-046-two-stage-timing/v1", "model_sha256": fmt.Sprintf("%x", modelHash),
		"observations": observations, "excluded_geometries": excluded, "fresh_holdout_sha256": freshHash,
		"online_scope":       "both weighted square stages after input encryption and before final decryption",
		"complete_scope":     "public quantization through rounded release, excludes setup, transport and untimed hidden check",
		"timing_eligibility": "diagnostic; requires every correctness gate and no supplied host reservation",
		"goos":               runtime.GOOS, "goarch": runtime.GOARCH, "go_version": runtime.Version(), "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc_environment": os.Getenv("GOGC")})
}
