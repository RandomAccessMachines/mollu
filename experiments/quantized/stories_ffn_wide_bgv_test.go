package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"io"
	"math/big"
	"math/bits"
	"os"
	"runtime"
	"slices"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/bgv/lintrans"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const wideBGVDegree, wideBGVQueries, wideBGVModel, wideBGVHidden = 8192, 32, 64, 172

var wideBGVPrimes = []uint64{166951923053936641, 166951923054542849}

type wideBGVFixture struct {
	Schema         string     `json:"schema"`
	ID             string     `json:"fixture_id"`
	Degree         int        `json:"ring_degree"`
	Queries        int        `json:"queries_per_request"`
	Primes         []string   `json:"plaintext_primes"`
	Input          [][]int64  `json:"input_rows"`
	Gate           [][]int64  `json:"gate_weights"`
	Up             [][]int64  `json:"up_weights"`
	Down           [][]int64  `json:"down_weights"`
	Contents       []string   `json:"output_contents"`
	Centers        []string   `json:"centers"`
	Numerators     []string   `json:"polynomial_numerators"`
	Denominators   []string   `json:"polynomial_denominators"`
	CenteredOutput [][]string `json:"exact_centered_outputs"`
}

func (f wideBGVFixture) validate(t *testing.T) {
	t.Helper()
	if f.Schema != "mollu/batch-057/stories260k-wide-bgv-fixture/v1" ||
		f.ID != "stories260k-layer0-central-factorials-b055-heldout-b054-v1" ||
		f.Degree != wideBGVDegree || f.Queries != wideBGVQueries || len(f.Primes) != len(wideBGVPrimes) ||
		len(f.Contents) != wideBGVModel || len(f.Centers) != wideBGVModel ||
		len(f.Numerators) != 9 || len(f.Denominators) != 9 || len(f.CenteredOutput) != 256 {
		t.Fatal("unexpected frozen BGV fixture shape")
	}
	for i, prime := range wideBGVPrimes {
		if f.Primes[i] != strconv.FormatUint(prime, 10) {
			t.Fatal("unexpected frozen plaintext prime")
		}
	}
	for _, matrix := range []struct {
		rows, columns int
		values        [][]int64
	}{{256, wideBGVModel, f.Input}, {wideBGVHidden, wideBGVModel, f.Gate},
		{wideBGVHidden, wideBGVModel, f.Up}, {wideBGVModel, wideBGVHidden, f.Down}} {
		if len(matrix.values) != matrix.rows {
			t.Fatal("unexpected frozen BGV matrix rows")
		}
		for _, row := range matrix.values {
			if len(row) != matrix.columns {
				t.Fatal("unexpected frozen BGV matrix columns")
			}
		}
	}
	for _, row := range f.CenteredOutput {
		if len(row) != wideBGVModel {
			t.Fatal("unexpected frozen reference width")
		}
	}
}

type wideBGVField uint64

func (f wideBGVField) mul(a, b uint64) uint64 {
	hi, lo := bits.Mul64(a, b)
	_, remainder := bits.Div64(hi, lo, uint64(f))
	return remainder
}

func (f wideBGVField) add(a, b uint64) uint64 { return (a + b) % uint64(f) }

func wideBGVInt(t *testing.T, decimal string) *big.Int {
	t.Helper()
	value, ok := new(big.Int).SetString(decimal, 10)
	if !ok {
		t.Fatal("malformed exact decimal", decimal)
	}
	return value
}

func (f wideBGVField) reduce(t *testing.T, decimal string) uint64 {
	value := wideBGVInt(t, decimal)
	return value.Mod(value, new(big.Int).SetUint64(uint64(f))).Uint64()
}

func (f wideBGVField) inverse(t *testing.T, decimal string) uint64 {
	t.Helper()
	result := new(big.Int).ModInverse(wideBGVInt(t, decimal), new(big.Int).SetUint64(uint64(f)))
	if result == nil {
		t.Fatal("nonunit in the frozen integer program", decimal)
	}
	return result.Uint64()
}

// Both BGV rows have the same feature-major geometry and contain different queries.
func wideBGVSlot(feature, query int) int {
	const queriesPerRow = wideBGVQueries / 2
	return query/queriesPerRow*(wideBGVDegree/2) + feature*queriesPerRow + query%queriesPerRow
}

type wideBGVProgram struct {
	field          wideBGVField
	coefficients   [9]uint64
	gate, up, down [][]uint64
	centers        []uint64
}

func newWideBGVProgram(t *testing.T, f wideBGVFixture, prime uint64) wideBGVProgram {
	t.Helper()
	field := wideBGVField(prime)
	signedMatrix := func(matrix [][]int64) [][]uint64 {
		out := make([][]uint64, len(matrix))
		for i, row := range matrix {
			out[i] = make([]uint64, len(row))
			for j, value := range row {
				out[i][j] = fieldJetResidue(value, prime)
			}
		}
		return out
	}
	p := wideBGVProgram{field: field, gate: signedMatrix(f.Gate), up: signedMatrix(f.Up),
		down: signedMatrix(f.Down), centers: make([]uint64, wideBGVModel)}
	for i := range p.coefficients {
		p.coefficients[i] = field.mul(field.reduce(t, f.Numerators[i]), field.inverse(t, f.Denominators[i]))
	}
	if p.coefficients[3] != 0 || p.coefficients[5] != 0 || p.coefficients[7] != 0 || p.coefficients[8] == 0 {
		t.Fatal("unexpected blocked polynomial support")
	}
	for i, row := range p.down {
		contentInverse := field.inverse(t, f.Contents[i])
		for j := range row {
			row[j] = field.mul(row[j], contentInverse)
		}
		p.centers[i] = field.reduce(t, f.Centers[i])
	}
	return p
}

func (p wideBGVProgram) references(t *testing.T, f wideBGVFixture, start int) map[string][]uint64 {
	t.Helper()
	stages := []string{"input", "gate", "up", "square", "fourth", "weighted_fourth", "gated", "down"}
	result := make(map[string][]uint64, len(stages))
	for _, stage := range stages {
		result[stage] = make([]uint64, wideBGVDegree)
	}
	field := p.field
	for query := range wideBGVQueries {
		x := f.Input[start+query]
		for feature := range wideBGVDegree / wideBGVQueries {
			slot := wideBGVSlot(feature, query)
			result["input"][slot] = fieldJetResidue(x[feature%wideBGVModel], uint64(field))
			if feature >= wideBGVHidden {
				continue
			}
			var gate, up uint64
			for i, word := range x {
				input := fieldJetResidue(word, uint64(field))
				gate = field.add(gate, field.mul(input, p.gate[feature][i]))
				up = field.add(up, field.mul(input, p.up[feature][i]))
			}
			result["gate"][slot], result["up"][slot] = gate, up
			v := field.mul(gate, gate)
			w := field.mul(v, v)
			result["square"][slot], result["fourth"][slot] = v, w
			a := p.coefficients
			result["weighted_fourth"][slot] = field.mul(w, field.add(field.mul(a[6], v), field.mul(a[8], w)))
			var horner uint64
			for _, coefficient := range slices.Backward(a[:]) {
				horner = field.add(field.mul(horner, gate), coefficient)
			}
			result["gated"][slot] = field.mul(up, horner)
		}
		for feature, weights := range p.down {
			dot := field.add(0, uint64(field)-p.centers[feature])
			for hidden, weight := range weights {
				dot = field.add(dot, field.mul(weight, result["gated"][wideBGVSlot(hidden, query)]))
			}
			if dot != field.reduce(t, f.CenteredOutput[start+query][feature]) {
				t.Fatalf("independent Horner reference differs from the exact fixture at row %d feature %d", start+query, feature)
			}
			for hiddenBlock := range wideBGVDegree / wideBGVQueries / wideBGVModel {
				result["down"][wideBGVSlot(hiddenBlock*wideBGVModel+feature, query)] = dot
			}
		}
	}
	return result
}

type wideBGVProfile struct {
	name      string
	qLogs     []int
	pLog      int
	invariant bool
}

var wideBGVProfiles = []wideBGVProfile{
	{"four-rescales", []int{32, 32, 32, 32}, 24, false},
	{"retained-scale-invariant", []int{60, 60}, 32, true},
}

func wideBGVParameters(t *testing.T, prime uint64, profile wideBGVProfile) bgv.Parameters {
	t.Helper()
	q0Generator := ring.NewNTTFriendlyPrimesGenerator(61, 2*wideBGVDegree)
	large, err := q0Generator.NextDownstreamPrimes(12)
	fieldJetRequire(t, err)
	const logN = 13
	var q, p []uint64
	if len(profile.qLogs) != 0 {
		q, p, err = rlwe.GenModuli(logN+1, profile.qLogs, []int{profile.pLog})
		fieldJetRequire(t, err)
	}
	q = append([]uint64{large[11]}, q...)
	params, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: logN, Q: q, P: p, PlaintextModulus: prime})
	fieldJetRequire(t, err)
	if params.MaxSlots() != wideBGVDegree {
		t.Fatal("incomplete plaintext batching")
	}
	modulus := big.NewInt(1)
	for _, limb := range append(slices.Clone(q), p...) {
		modulus.Mul(modulus, new(big.Int).SetUint64(limb))
		if slices.Contains(params.RingQMul().ModuliChain(), limb) || limb == prime {
			t.Fatal("non-coprime realized wide BGV bases")
		}
	}
	if modulus.BitLen() > 214 {
		t.Fatal("wide BGV profile exceeds the exact ordinary-LWE screening budget")
	}
	return params
}

func wideBGVCenter(x, q int64) int64 {
	r := (x + q/2) % q
	if r < 0 {
		r += q
	}
	return r - q/2
}

func TestBatch057WideBGVDecoder(t *testing.T) {
	for _, prime := range wideBGVPrimes {
		p := wideBGVParameters(t, prime, wideBGVProfile{})
		q := p.Q()[0]
		enc := bgv.NewEncoder(p)
		plain := bgv.NewPlaintext(p, 0)
		plain.IsNTT, plain.IsBatched = false, false
		for _, noise := range []int64{-19, -7, -6, 0, 6, 7, 19} {
			plain.Value.Coeffs[0][0] = fieldJetResidue(noise, q)
			decoded := make([]uint64, p.N())
			fieldJetRequire(t, enc.Decode(plain, decoded))
			want := fieldJetResidue(wideBGVCenter(int64(prime)*noise, int64(q)), prime)
			if decoded[0] != want || (want == 0) != (noise >= -6 && noise <= 6) {
				t.Fatalf("level-zero phase %d at T=%d: decoder=%d, expected=%d", noise, prime, decoded[0], want)
			}
			for _, slot := range decoded[1:] {
				if slot != 0 {
					t.Fatal("unexpected change outside the unbatched witness coefficient")
				}
			}
		}
	}
}

type wideBGVStage struct {
	Name       string `json:"stage"`
	Level      int    `json:"level"`
	Scale      uint64 `json:"scale_mod_t"`
	Checked    int    `json:"checked_slots"`
	Mismatches int    `json:"mismatches"`
	FirstSlot  *int   `json:"first_mismatching_slot,omitempty"`
	FirstGot   uint64 `json:"first_mismatching_got,omitempty"`
	FirstWant  uint64 `json:"first_mismatching_want,omitempty"`
	Residual   string `json:"max_centered_phase_difference"`
	ZeroWraps  *int   `json:"fresh_zero_wrapped_coefficients,omitempty"`
}

type wideBGVResult struct {
	Profile   string                      `json:"profile"`
	Prime     uint64                      `json:"plaintext_prime"`
	Q         []uint64                    `json:"q"`
	P         []uint64                    `json:"p"`
	Xs        ring.DistributionParameters `json:"secret_distribution"`
	Xe        ring.DistributionParameters `json:"error_distribution"`
	KeyCaps   map[uint64]int              `json:"galois_key_caps"`
	RelinCap  int                         `json:"relinearization_key_cap"`
	Diagonals []int                       `json:"prepared_diagonal_counts"`
	KeyBytes  int64                       `json:"serialized_evaluation_bank_bytes"`
	Keys      []wideBGVKeyResult          `json:"key_draws"`
}

type wideBGVKeyResult struct {
	Index   int                    `json:"index"`
	Request []wideBGVRequestResult `json:"requests"`
}

type wideBGVRequestResult struct {
	Start        int            `json:"first_held_out_row"`
	Stages       []wideBGVStage `json:"stage_observations"`
	FirstFailure string         `json:"first_pipeline_residue_failure,omitempty"`
	RequestBytes int            `json:"request_bytes"`
	ReplyBytes   int            `json:"unreduced_reply_bytes"`
	Exact        bool           `json:"whole_pipeline_exact"`
}

func wideBGVTransform(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, level int,
	weights [][]uint64, down bool,
) lintrans.LinearTransformation {
	t.Helper()
	d := lintrans.Diagonals[uint64]{}
	const rowWidth, queriesPerRow = wideBGVDegree / 2, wideBGVQueries / 2
	for output, weights := range weights {
		for input, weight := range weights {
			if weight == 0 {
				continue
			}
			feature, offset := output, (input-output)&(wideBGVModel-1)
			if down {
				block := input &^ (wideBGVModel - 1)
				feature, offset = block+output, input-(block+output)
			}
			shift := (offset * queriesPerRow) & (rowWidth - 1)
			if d[shift] == nil {
				d[shift] = make([]uint64, wideBGVDegree)
			}
			for query := range wideBGVQueries {
				d[shift][wideBGVSlot(feature, query)] = weight
			}
		}
	}
	transform := lintrans.NewLinearTransformation(p, lintrans.Parameters{
		DiagonalsIndexList: d.DiagonalsIndexList(), LevelQ: level, LevelP: 0,
		Scale: p.DefaultScale(), LogDimensions: p.LogMaxDimensions(), LogBabyStepGiantStepRatio: 0,
	})
	fieldJetRequire(t, lintrans.Encode(enc, d, transform))
	return transform
}

func wideBGVInspect(t *testing.T, p bgv.Parameters, enc *bgv.Encoder, dec *rlwe.Decryptor,
	name string, ct *rlwe.Ciphertext, expected []uint64, freshZero bool,
) (wideBGVStage, []uint64) {
	t.Helper()
	if ct.Degree() != 1 || !ct.IsNTT || !ct.IsBatched || ct.LogDimensions != p.LogMaxDimensions() ||
		ct.IsMontgomery || ct.Scale.Mod == nil || ct.Scale.Mod.Uint64() != p.PlaintextModulus() ||
		ct.Scale.Uint64() == 0 || ct.Scale.Uint64() >= p.PlaintextModulus() {
		t.Fatalf("malformed BGV metadata at %s: %+v", name, ct.MetaData)
	}
	phase := dec.DecryptNew(ct)
	actual := make([]uint64, p.MaxSlots())
	fieldJetRequire(t, enc.Decode(phase, actual))
	record := wideBGVStage{Name: name, Level: ct.Level(), Scale: ct.Scale.Uint64(), Checked: len(actual)}
	for i, want := range expected {
		if actual[i] != want {
			if record.FirstSlot == nil {
				record.FirstSlot, record.FirstGot, record.FirstWant = &i, actual[i], want
			}
			record.Mismatches++
		}
	}
	q := p.RingQ().AtLevel(ct.Level())
	ref := bgv.NewPlaintext(p, ct.Level())
	*ref.MetaData = *ct.MetaData
	fieldJetRequire(t, enc.Encode(expected, ref))
	q.Sub(phase.Value, ref.Value, phase.Value)
	q.INTT(phase.Value, phase.Value)
	coefficients := make([]*big.Int, p.N())
	for i := range coefficients {
		coefficients[i] = new(big.Int)
	}
	q.PolyToBigintCentered(phase.Value, 1, coefficients)
	maxDifference, magnitude := new(big.Int), new(big.Int)
	for _, coefficient := range coefficients {
		if magnitude.Abs(coefficient).Cmp(maxDifference) > 0 {
			maxDifference.Set(magnitude)
		}
	}
	record.Residual = maxDifference.String()
	if freshZero {
		if ct.Level() != 0 || maxDifference.Cmp(big.NewInt(19)) > 0 {
			t.Fatal("fresh zero did not expose an in-support single-limb error")
		}
		T, q0 := int64(p.PlaintextModulus()), int64(p.Q()[0])
		wrapped, plainT := 0, p.RingT().NewPoly()
		for i, coefficient := range coefficients {
			unwrapped := coefficient.Int64() * T
			centered := wideBGVCenter(unwrapped, q0)
			if centered != unwrapped {
				wrapped++
			}
			plainT.Coeffs[0][i] = fieldJetResidue(centered, uint64(T))
		}
		want := make([]uint64, p.MaxSlots())
		fieldJetRequire(t, enc.DecodeRingT(plainT, ct.Scale, want))
		if !slices.Equal(want, actual) || (wrapped == 0) != (record.Mismatches == 0) {
			t.Fatal("native decryption differs from the independent coefficient-wrap oracle")
		}
		record.ZeroWraps = &wrapped
	}
	return record, actual
}

func wideBGVVerifyCRT(t *testing.T, f wideBGVFixture, start int, first, second []uint64) {
	t.Helper()
	p0, p1 := new(big.Int).SetUint64(wideBGVPrimes[0]), new(big.Int).SetUint64(wideBGVPrimes[1])
	product := new(big.Int).Mul(p0, p1)
	half := new(big.Int).Rsh(new(big.Int).Set(product), 1)
	inverse := new(big.Int).ModInverse(p0, p1)
	for query := range wideBGVQueries {
		for feature := range wideBGVModel {
			slot := wideBGVSlot(feature, query)
			a, b := new(big.Int).SetUint64(first[slot]), new(big.Int).SetUint64(second[slot])
			b.Sub(b, a).Mul(b, inverse).Mod(b, p1).Mul(b, p0).Add(b, a)
			if b.Cmp(half) > 0 {
				b.Sub(b, product)
			}
			if b.Cmp(wideBGVInt(t, f.CenteredOutput[start+query][feature])) != 0 {
				t.Fatalf("actual recovered CRT output differs at row %d feature %d", start+query, feature)
			}
		}
	}
}

type wideBGVRun struct {
	params      bgv.Parameters
	program     wideBGVProgram
	profile     wideBGVProfile
	encoder     *bgv.Encoder
	projections []lintrans.LinearTransformation
	down        lintrans.LinearTransformation
	caps        map[uint64]int
	collapse    []int
}

func newWideBGVRun(t *testing.T, fixture wideBGVFixture, prime uint64, profile wideBGVProfile) wideBGVRun {
	t.Helper()
	p := wideBGVParameters(t, prime, profile)
	enc, program := bgv.NewEncoder(p), newWideBGVProgram(t, fixture, prime)
	last := p.MaxLevel()
	if !profile.invariant {
		last -= 4
	}
	projections := []lintrans.LinearTransformation{
		wideBGVTransform(t, p, enc, p.MaxLevel(), program.gate, false),
		wideBGVTransform(t, p, enc, p.MaxLevel(), program.up, false),
	}
	down := wideBGVTransform(t, p, enc, last, program.down, true)
	keyCaps := make(map[uint64]int)
	for _, transform := range append(slices.Clone(projections), down) {
		for _, gal := range transform.GaloisElements(p) {
			if gal != 1 {
				keyCaps[gal] = max(keyCaps[gal], transform.LevelQ)
			}
		}
	}
	collapse := []int{wideBGVModel * wideBGVQueries / 2, wideBGVModel * wideBGVQueries}
	for _, shift := range collapse {
		gal := p.GaloisElement(shift)
		keyCaps[gal] = max(keyCaps[gal], last)
	}
	return wideBGVRun{params: p, program: program, profile: profile, encoder: enc,
		projections: projections, down: down, caps: keyCaps, collapse: collapse}
}

func (r wideBGVRun) evaluate(t *testing.T, f wideBGVFixture, evaluator *bgv.Evaluator, linear *lintrans.Evaluator,
	encryptor *rlwe.Encryptor, decryptor *rlwe.Decryptor, start int,
) (wideBGVRequestResult, []uint64) {
	t.Helper()
	p, enc := r.params, r.encoder
	refs := r.program.references(t, f, start)
	obs := wideBGVRequestResult{Start: start}
	scale := p.DefaultScale()
	if r.profile.invariant {
		Q := p.RingQ().ModulusAtLevel[p.MaxLevel()]
		negativeQ := new(big.Int).Neg(Q)
		scale = p.NewScale(negativeQ.Mod(negativeQ, new(big.Int).SetUint64(p.PlaintextModulus())))
		if bgv.MulScaleInvariant(p, scale, scale, p.MaxLevel()).Cmp(scale) != 0 {
			t.Fatal("the retained multiplication profile lost its fixed-point scale")
		}
	}
	encrypt := func(values []uint64, level int) *rlwe.Ciphertext {
		plain := bgv.NewPlaintext(p, level)
		plain.Scale = scale
		fieldJetRequire(t, enc.Encode(values, plain))
		ct, err := encryptor.EncryptNew(plain)
		fieldJetRequire(t, err)
		return ct
	}
	inspect := func(name string, ct *rlwe.Ciphertext, expected []uint64, diagnostic bool) []uint64 {
		record, actual := wideBGVInspect(t, p, enc, decryptor, name, ct, expected, name == "fresh_zero_level_zero")
		obs.Stages = append(obs.Stages, record)
		if record.Mismatches != 0 && !diagnostic && obs.FirstFailure == "" {
			obs.FirstFailure = name
		}
		return actual
	}
	if start == 0 {
		zero := make([]uint64, p.N())
		inspect("fresh_zero_level_zero", encrypt(zero, 0), zero, true)
		inspect("fresh_input_level_zero", encrypt(refs["input"], 0), refs["input"], true)
	}
	transport := func(ct *rlwe.Ciphertext) (*rlwe.Ciphertext, int) {
		wire, err := ct.MarshalBinary()
		fieldJetRequire(t, err)
		back := new(rlwe.Ciphertext)
		fieldJetRequire(t, back.UnmarshalBinary(wire))
		if len(wire) != ct.BinarySize() || !ct.Equal(back) {
			t.Fatal("wide BGV ciphertext does not round trip exactly")
		}
		return back, len(wire)
	}
	ct, size := transport(encrypt(refs["input"], p.MaxLevel()))
	obs.RequestBytes = size
	inspect("input", ct, refs["input"], false)
	branches, err := linear.EvaluateManyNew(ct, r.projections)
	fieldJetRequire(t, err)
	g, u := branches[0], branches[1]
	inspect("gate", g, refs["gate"], false)
	inspect("up", u, refs["up"], false)
	product := func(a, b *rlwe.Ciphertext, stage string) *rlwe.Ciphertext {
		value, err := evaluator.MulRelinNew(a, b)
		fieldJetRequire(t, err)
		level := min(a.Level(), b.Level())
		if !r.profile.invariant {
			fieldJetRequire(t, evaluator.Rescale(value, value))
			level--
		}
		if value.Level() != level {
			t.Fatalf("product at %s used Q level %d, want %d", stage, value.Level(), level)
		}
		inspect(stage, value, refs[stage], false)
		return value
	}
	scalar := func(value *rlwe.Ciphertext, factor uint64) *rlwe.Ciphertext {
		out := value.CopyNew()
		fieldJetRequire(t, evaluator.Mul(value, factor, out))
		return out
	}
	add := func(a *rlwe.Ciphertext, b rlwe.Operand) *rlwe.Ciphertext {
		out := a.CopyNew()
		fieldJetRequire(t, evaluator.Add(a, b, out))
		return out
	}
	a := r.program.coefficients
	v := product(g, g, "square")
	w := product(v, v, "fourth")
	weighted := product(w, add(scalar(v, a[6]), scalar(w, a[8])), "weighted_fourth")
	gate := add(add(add(add(weighted, scalar(w, a[4])), scalar(v, a[2])), scalar(g, a[1])), a[0])
	h := product(u, gate, "gated")
	if h.Level() != r.down.LevelQ {
		t.Fatal("the gated block reached a different down-map basis")
	}
	output, err := linear.EvaluateNew(h, r.down)
	fieldJetRequire(t, err)
	for _, shift := range r.collapse {
		rotation, err := evaluator.RotateColumnsNew(output, shift)
		fieldJetRequire(t, err)
		fieldJetRequire(t, evaluator.Add(output, rotation, output))
	}
	centers := make([]uint64, p.N())
	for feature := range wideBGVDegree / wideBGVQueries {
		for query := range wideBGVQueries {
			centers[wideBGVSlot(feature, query)] = r.program.centers[feature%wideBGVModel]
		}
	}
	fieldJetRequire(t, evaluator.Sub(output, centers, output))
	output, obs.ReplyBytes = transport(output)
	decoded := inspect("down", output, refs["down"], false)
	obs.Exact = obs.FirstFailure == ""
	if r.profile.invariant && obs.Exact {
		rescaler := *evaluator
		rescaler.ScaleInvariant = false
		terminal := output.CopyNew()
		for terminal.Level() > 0 {
			fieldJetRequire(t, rescaler.Rescale(terminal, terminal))
			name := "down_rescaled_to_" + strconv.Itoa(terminal.Level()+1) + "_limbs"
			inspect(name, terminal, refs["down"], true)
		}
	}
	return obs, decoded
}

func (r wideBGVRun) draw(t *testing.T, fixture wideBGVFixture, draw int, starts []int) (wideBGVKeyResult, [][]uint64, int64) {
	t.Helper()
	p := r.params
	gen := rlwe.NewKeyGenerator(p)
	sk := gen.GenSecretKeyNew()
	elements := make([]uint64, 0, len(r.caps))
	for id := range r.caps {
		elements = append(elements, id)
	}
	slices.Sort(elements)
	keys := make([]*rlwe.GaloisKey, 0, len(elements))
	for _, id := range elements {
		level := r.caps[id]
		keys = append(keys, gen.GenGaloisKeyNew(id, sk, rlwe.EvaluationKeyParameters{LevelQ: &level}))
	}
	bank := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), keys...)
	keyBytes, err := bank.WriteTo(io.Discard)
	fieldJetRequire(t, err)
	evaluator := bgv.NewEvaluator(p, bank, r.profile.invariant)
	linear := lintrans.NewEvaluator(evaluator)
	encryptor, decryptor := rlwe.NewEncryptor(p, sk), rlwe.NewDecryptor(p, sk)
	obs := wideBGVKeyResult{Index: draw}
	clear := make([][]uint64, 0, len(starts))
	for _, start := range starts {
		result, output := r.evaluate(t, fixture, evaluator, linear, encryptor, decryptor, start)
		obs.Request = append(obs.Request, result)
		clear = append(clear, output)
	}
	return obs, clear, keyBytes
}

func TestBatch057WideBGV(t *testing.T) {
	path := os.Getenv("MOLLU_WIDE_BGV_FIXTURE")
	if path == "" {
		t.Skip("requires the frozen Batch 057 wide BGV fixture")
	}
	raw, err := os.ReadFile(path)
	fieldJetRequire(t, err)
	fixtureSHA := sha256.Sum256(raw)
	if hex.EncodeToString(fixtureSHA[:]) != "35b657333782cc65b50229b6a8849332b440e157eef5ff1831e65e551a72519f" {
		t.Fatal("the submitted full-ring fixture differs from the frozen bytes")
	}
	var f wideBGVFixture
	fieldJetRequire(t, json.Unmarshal(raw, &f))
	f.validate(t)
	compiled, err := os.Executable()
	fieldJetRequire(t, err)
	executable, err := os.ReadFile(compiled)
	fieldJetRequire(t, err)
	resultPath := os.Getenv("MOLLU_WIDE_BGV_RECEIPT")
	sourceSHA := os.Getenv("MOLLU_WIDE_BGV_SOURCE_SHA256")
	if digest, err := hex.DecodeString(sourceSHA); err != nil || len(digest) != sha256.Size || resultPath == "" {
		t.Fatal("an explicit source digest and new output receipt path are required")
	}
	results := make([]wideBGVResult, 0, len(wideBGVProfiles)*len(wideBGVPrimes))
	for _, profile := range wideBGVProfiles {
		var byLane [2][3][]uint64
		var exact [2][3]bool
		for lane, prime := range wideBGVPrimes {
			r := newWideBGVRun(t, f, prime, profile)
			p := r.params
			result := wideBGVResult{Profile: profile.name, Prime: prime, Q: p.Q(), P: p.P(), Xs: p.Xs(), Xe: p.Xe(),
				KeyCaps: r.caps, RelinCap: p.MaxLevel(), Diagonals: []int{len(r.projections[0].Vec), len(r.projections[1].Vec), len(r.down.Vec)}}
			for draw := range 3 {
				obs, decoded, keyBytes := r.draw(t, f, draw, []int{0})
				result.Keys = append(result.Keys, obs)
				result.KeyBytes = keyBytes
				byLane[lane][draw], exact[lane][draw] = decoded[0], obs.Request[0].Exact
				t.Logf("%s at T=%d key %d exact=%t first failure=%q", profile.name, prime, draw, obs.Request[0].Exact, obs.Request[0].FirstFailure)
			}
			results = append(results, result)
		}
		allExact := true
		for draw := range 3 {
			if exact[0][draw] && exact[1][draw] {
				wideBGVVerifyCRT(t, f, 0, byLane[0][draw], byLane[1][draw])
			} else {
				allExact = false
			}
		}
		if allExact {
			// Qualification on the rest of the fixed public cohort uses a separate key pair.
			starts := []int{32, 64, 96, 128, 160, 192, 224}
			var clear [2][][]uint64
			for lane, prime := range wideBGVPrimes {
				r := newWideBGVRun(t, f, prime, profile)
				obs, decoded, _ := r.draw(t, f, 3, starts)
				index := len(results) - len(wideBGVPrimes) + lane
				results[index].Keys = append(results[index].Keys, obs)
				clear[lane] = decoded
			}
			for j, start := range starts {
				if results[len(results)-2].Keys[3].Request[j].Exact && results[len(results)-1].Keys[3].Request[j].Exact {
					wideBGVVerifyCRT(t, f, start, clear[0][j], clear[1][j])
				}
			}
		}
	}
	hash := sha256.Sum256(executable)
	receipt := map[string]any{
		"schema": "mollu/batch-057/stories260k-wide-bgv-cpu/v1", "fixture_id": f.ID,
		"fixture_sha256": hex.EncodeToString(fixtureSHA[:]), "source_sha256": sourceSHA,
		"executable_sha256": hex.EncodeToString(hash[:]), "go_version": runtime.Version(),
		"goos": runtime.GOOS, "goarch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"lattigo_version": "v6.2.0", "ring_degree": wideBGVDegree, "queries_per_request": wideBGVQueries,
		"profiles": results, "kind": "correctness-only CPU screen with fresh entropy",
	}
	file, err := os.OpenFile(resultPath, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0600)
	fieldJetRequire(t, err)
	encoder := json.NewEncoder(file)
	encoder.SetIndent("", "  ")
	err = encoder.Encode(receipt)
	closeErr := file.Close()
	fieldJetRequire(t, err)
	fieldJetRequire(t, closeErr)
}
