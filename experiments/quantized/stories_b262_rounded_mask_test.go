package quantized

import (
	"crypto/sha256"
	"fmt"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const (
	b262Q0     uint64 = 16580609
	b262D      uint64 = 549755486209
	b262P      uint64 = 65537
	b262N             = 16384
	b262Lanes         = 32
	b262Feats         = 64
	b262Heads         = 8
	b262Stride        = 256
	b262Center int64  = -9 * (1 << 44)
)

var b262Fields = [2]uint64{14123009, 14155777}
var b262Variants = [4]string{"00", "10", "01", "11"}

type b262Fixture struct {
	Schema string `json:"schema"`
	B219   string `json:"b219_sha256"`
	B170   string `json:"b170_sha256"`
	Rows   []struct {
		Tokens [2]int                      `json:"tokens"`
		Gain   [b262Heads]int64            `json:"gain"`
		Diff   [b262Feats][b262Heads]int64 `json:"difference"`
		Offset [b262Feats]int64            `json:"offset"`
	} `json:"rows"`
}

type b262Key struct {
	Gal      uint64 `json:"gal"`
	QLevel   int    `json:"q_level"`
	PLevel   int    `json:"p_level"`
	Rows     int    `json:"rows"`
	Seeded   int    `json:"seeded_bytes"`
	Expanded int    `json:"expanded_bytes"`
	SHA      string `json:"sha256"`
}

type b262Mismatch struct {
	Slot     int    `json:"slot"`
	Expected uint64 `json:"expected"`
	Observed uint64 `json:"observed"`
}

type b262Stage struct {
	Stage string        `json:"stage"`
	Level int           `json:"level"`
	Scale uint64        `json:"scale"`
	Wrong int           `json:"wrong_slots"`
	First *b262Mismatch `json:"first_wrong"`
}

type b262Case struct {
	Variant          string      `json:"variant"`
	Stages           []b262Stage `json:"stages"`
	Residual         []uint64    `json:"residual_query_feature_residues"`
	Energy           []uint64    `json:"low_energy_query_residues"`
	ResidualReplicas int         `json:"residual_replica_misses"`
	EnergyReplicas   int         `json:"low_energy_replica_misses"`
}

type b262Carry struct {
	At int       `json:"coordinate"`
	Q0 [4]uint64 `json:"high_q0"`
	D  [4]uint64 `json:"high_d"`
	Lo [4]uint64 `json:"low_q0"`
}

type b262Rectangle struct {
	Head     int        `json:"identical_head_masks"`
	Body     int        `json:"paired_body_projection"`
	Square   int        `json:"square_mask_differences"`
	Relin    int        `json:"fixed_relinearization_mask"`
	High     int        `json:"zero_mixed_high_mask"`
	Rounding int        `json:"two_component_rounding"`
	Counts   [3]int     `json:"mixed_low_counts_negative_zero_positive"`
	Negative *b262Carry `json:"first_negative"`
	Positive *b262Carry `json:"first_positive"`
}

type b262FieldRun struct {
	T         uint64        `json:"t"`
	Frames    [3]string     `json:"request_frame_sha256"`
	Ingress   []b262Stage   `json:"ingress"`
	Variants  [4]b262Case   `json:"variants"`
	Rectangle b262Rectangle `json:"rectangle"`
}

type b262Draw struct {
	Index  int             `json:"draw"`
	Keys   []b262Key       `json:"keys"`
	Fields [2]b262FieldRun `json:"fields"`
}

func b262Params(t *testing.T, field uint64) bgv.Parameters {
	t.Helper()
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 14,
		Q: []uint64{b262Q0, b262D}, P: []uint64{b262P}, PlaintextModulus: field})
	checkSignedCKKSError(t, err)
	if p.N() != b262N || p.MaxSlots() != b262N || p.Xs() != rlwe.DefaultXs || p.Xe() != rlwe.DefaultXe {
		t.Fatal("B262 full slot or independent native sampler contract changed")
	}
	return p
}

func b262Issue(t *testing.T, p bgv.Parameters, gen *rlwe.KeyGenerator, sk *rlwe.SecretKey) (*rlwe.MemEvaluationKeySet, []b262Key) {
	t.Helper()
	one, zero := 1, 0
	config := rlwe.EvaluationKeyParameters{LevelQ: &one, LevelP: &zero, Compressed: true}
	expand := func(g uint64, src b249IO, key *rlwe.EvaluationKey) b262Key {
		data, err := src.MarshalBinary()
		checkSignedCKKSError(t, err)
		if len(data) != src.BinarySize() || !key.IsCompressed() || key.LevelQ() != 1 || key.LevelP() != 0 ||
			key.BaseRNSDecompositionVectorSize() != 2 || key.BaseTwoDecomposition != 0 {
			t.Fatal("B262 expected a seeded Q1, one-P singleton key")
		}
		checkSignedCKKSError(t, key.Expand(p, nil))
		key.Seed = nil
		return b262Key{g, 1, 0, 2, len(data), src.BinarySize(), fmt.Sprintf("%x", sha256.Sum256(data))}
	}
	rlk := gen.GenRelinearizationKeyNew(sk, config)
	ledger := []b262Key{expand(0, rlk, &rlk.EvaluationKey)}
	var gks []*rlwe.GaloisKey
	for _, id := range []uint64{p.GaloisElement(2048), p.GaloisElement(4096), p.GaloisElementForRowRotation()} {
		key := gen.GenGaloisKeyNew(id, sk, config)
		ledger = append(ledger, expand(id, key, &key.EvaluationKey))
		gks = append(gks, key)
	}
	return rlwe.NewMemEvaluationKeySet(rlk, gks...), ledger
}

func b262Mod(value int64, modulus uint64) uint64 {
	remainder := value % int64(modulus)
	if remainder < 0 {
		remainder += int64(modulus)
	}
	return uint64(remainder)
}

func b262Centered(value, modulus uint64) int64 {
	if 2*value > modulus {
		return int64(value) - int64(modulus)
	}
	return int64(value)
}

func b262Coordinate(slot int) (q, f, h int) {
	return slot % b262Lanes, (slot / b262Lanes) % b262Feats, slot / (b262Lanes * b262Feats)
}

func b262Read(t *testing.T, p bgv.Parameters, dec *rlwe.Decryptor, enc *bgv.Encoder, ct *rlwe.Ciphertext,
	name string, want func(int) int64, level, degree int, project bool) (b262Stage, []uint64) {
	t.Helper()
	field := p.PlaintextModulus()
	scale := uint64(1)
	if level == 0 {
		scale = ring.ModExp(b262D%field, field-2, field)
	}
	if ct.Level() != level || ct.Degree() != degree || ct.Slots() != b262N || !ct.IsNTT ||
		ct.IsMontgomery || !ct.IsBatched || ct.Scale.Uint64() != scale || ct.Scale.Mod == nil || ct.Scale.Mod.Uint64() != field {
		t.Fatalf("B262 %s metadata: degree %d level %d scale %d", name, ct.Degree(), ct.Level(), ct.Scale.Uint64())
	}
	phase := dec.DecryptNew(ct)
	if project {
		// The diagnostic decryption stays outside the evaluator. Extracting
		// stride zero of the phase implements the exact module contraction.
		p.RingQ().AtLevel(level).INTT(phase.Value, phase.Value)
		phase.IsNTT = false
		for _, limb := range phase.Value.Coeffs {
			for j := range limb {
				if j%b262Stride != 0 {
					limb[j] = 0
				}
			}
		}
	}
	words := make([]uint64, b262N)
	checkSignedCKKSError(t, enc.Decode(phase, words))
	stage := b262Stage{Stage: name, Level: level, Scale: scale}
	for slot, value := range words {
		wantWord := b262Mod(want(slot), field)
		if value != wantWord {
			stage.Wrong++
			if stage.First == nil {
				stage.First = &b262Mismatch{slot, wantWord, value}
			}
		}
	}
	return stage, words
}

func b262FirstReplica(words []uint64, energy bool) ([]uint64, int) {
	n := b262Lanes
	if !energy {
		n *= b262Feats
	}
	result := make([]uint64, n)
	for j, value := range words[:n] {
		out := j
		if !energy {
			q, f, _ := b262Coordinate(j)
			out = q*b262Feats + f
		}
		result[out] = value
	}
	misses := 0
	for j, value := range words {
		if value != words[j%n] {
			misses++
		}
	}
	return result, misses
}

func b262CheckDrop(t *testing.T, p bgv.Parameters, high, low *rlwe.Ciphertext, slot int, report *b262Rectangle) (in, out ring.Poly) {
	t.Helper()
	h := p.RingQ()
	l := h.AtLevel(0)
	inv := ring.ModExp(b262D%b262Q0, b262Q0-2, b262Q0)
	for part := range high.Value {
		a, b := h.NewPoly(), l.NewPoly()
		h.INTT(high.Value[part], a)
		l.INTT(low.Value[part], b)
		for j, last := range a.Coeffs[1] {
			rem := b262Centered(last, b262D)
			want := b262Mod(int64(a.Coeffs[0][j])-rem, b262Q0) * inv % b262Q0
			if b.Coeffs[0][j] != want {
				t.Fatalf("B262 variant %d, part %d coordinate %d: native division differs from signed remainder", slot, part, j)
			}
			report.Rounding++
		}
		if part == 1 {
			in, out = a, b
		}
	}
	return
}

func b262CheckRectangle(t *testing.T, high, low [4]ring.Poly, report *b262Rectangle) {
	t.Helper()
	for i := range low[0].Coeffs[0] {
		carry := b262Carry{At: i}
		for j := range high {
			carry.Q0[j], carry.D[j], carry.Lo[j] = high[j].Coeffs[0][i], high[j].Coeffs[1][i], low[j].Coeffs[0][i]
		}
		mixed := func(values [4]uint64) int64 {
			return int64(values[3]) - int64(values[1]) - int64(values[2]) + int64(values[0])
		}
		if mixed(carry.Q0)%int64(b262Q0) != 0 || mixed(carry.D)%int64(b262D) != 0 {
			t.Fatalf("B262 projected high mixed mask at %d", i)
		}
		report.High += 2
		a, b, c, d := b262Centered(carry.D[0], b262D), b262Centered(carry.D[1], b262D),
			b262Centered(carry.D[2], b262D), b262Centered(carry.D[3], b262D)
		numerator := b + c - a - d
		observed := b262Centered(b262Mod(mixed(carry.Lo), b262Q0), b262Q0)
		if observed < -1 || observed > 1 || observed*int64(b262D) != numerator {
			t.Fatalf("B262 mixed carry at %d does not match the four signed remainders", i)
		}
		report.Counts[observed+1]++
		if observed < 0 && report.Negative == nil {
			report.Negative = &carry
		}
		if observed > 0 && report.Positive == nil {
			report.Positive = &carry
		}
	}
}

func b262CheckBody(t *testing.T, q *ring.Ring, body, base ring.Poly) ring.Poly {
	t.Helper()
	delta, coefficients := q.NewPoly(), q.NewPoly()
	q.Sub(body, base, delta)
	q.INTT(delta, coefficients)
	for level, limb := range coefficients.Coeffs {
		qi := q.SubRings[level].Modulus
		for j := 1; j < b262N; j++ {
			if (j%4 != 0 && limb[j] != 0) || (limb[j]+limb[b262N-j])%qi != 0 {
				t.Fatalf("B262 head-fixed body difference in limb %d at %d", level, j)
			}
		}
	}
	return delta
}

func b262RunField(t *testing.T, fixture *b262Fixture, p bgv.Parameters, sk *rlwe.SecretKey, bank *rlwe.MemEvaluationKeySet) b262FieldRun {
	t.Helper()
	out := b262FieldRun{T: p.PlaintextModulus()}
	qRing := p.RingQ()
	enc, dec := bgv.NewEncoder(p), rlwe.NewDecryptor(p, sk)
	encryptor, evaluator := rlwe.NewEncryptor(p, sk), bgv.NewEvaluator(p, bank)
	makePlain := func(values []int64) *rlwe.Plaintext {
		pt := bgv.NewPlaintext(p, 1)
		checkSignedCKKSError(t, enc.Encode(values, pt))
		return pt
	}
	var columns [3][]int64
	var inputs [3]*rlwe.Ciphertext
	var perturbations [2]*rlwe.Plaintext
	for f := range perturbations {
		delta := make([]int64, b262N)
		for h := 0; h < b262Heads; h++ {
			delta[b262Lanes*(f+b262Feats*h)] = 1
		}
		perturbations[f] = makePlain(delta)
	}
	for j, name := range []string{"gain", "difference", "offset"} {
		columns[j] = make([]int64, b262N)
		for s := range columns[j] {
			qi, f, h := b262Coordinate(s)
			row := fixture.Rows[qi]
			columns[j][s] = [3]int64{row.Gain[h], row.Diff[f][h], row.Offset[f]}[j]
		}
		ct, err := encryptor.EncryptNew(makePlain(columns[j]))
		checkSignedCKKSError(t, err)
		inputs[j] = ct
		data, err := ct.MarshalBinary()
		checkSignedCKKSError(t, err)
		out.Frames[j] = fmt.Sprintf("%x", sha256.Sum256(data))
		stage, _ := b262Read(t, p, dec, enc, ct, name, func(s int) int64 { return columns[j][s] }, 1, 1, false)
		out.Ingress = append(out.Ingress, stage)
	}
	tensor, err := evaluator.MulNew(inputs[0], inputs[1])
	checkSignedCKKSError(t, err)
	product, err := evaluator.RelinearizeNew(tensor)
	checkSignedCKKSError(t, err)
	partial := func(s int) int64 { return columns[0][s] * columns[1][s] }
	for j, pair := range []struct {
		name string
		ct   *rlwe.Ciphertext
	}{{"tensor", tensor}, {"product", product}} {
		stage, _ := b262Read(t, p, dec, enc, pair.ct, pair.name, partial, 1, 2-j, false)
		out.Ingress = append(out.Ingress, stage)
	}
	base, err := evaluator.AddNew(product, inputs[2])
	checkSignedCKKSError(t, err)
	var baseHeads [4]ring.Poly
	var highMasks, lowMasks [4]ring.Poly
	var baseBody, baseMask, baseC2, baseCorrection ring.Poly
	for j, name := range b262Variants {
		result := b262Case{Variant: name}
		x := base.CopyNew()
		for f := range perturbations {
			if name[f] == '1' {
				checkSignedCKKSError(t, evaluator.Add(x, perturbations[f], x))
			}
		}
		merged := func(s int) int64 {
			qi, f, _ := b262Coordinate(s)
			a := partial(s) + columns[2][s]
			if qi == 0 && f < 2 && name[f] == '1' {
				a++
			}
			return a
		}
		var resWord [b262Lanes * b262Feats]int64
		var enWord [b262Lanes]int64
		for s := range resWord {
			for h := 0; h < b262Heads; h++ {
				resWord[s] += merged(s + h*b262Lanes*b262Feats)
			}
			enWord[s%b262Lanes] += resWord[s] * resWord[s]
		}
		residualWord := func(s int) int64 { return resWord[s%len(resWord)] }
		squareWord := func(s int) int64 { v := residualWord(s); return v * v }
		energyWord := func(s int) int64 { return enWord[s%b262Lanes] + b262Center }
		stage, _ := b262Read(t, p, dec, enc, x, "merged", merged, 1, 1, false)
		result.Stages = append(result.Stages, stage)
		for step := range baseHeads {
			if j == 0 {
				baseHeads[step] = *x.Value[1].CopyNew()
			} else if !qRing.Equal(x.Value[1], baseHeads[step]) {
				t.Fatalf("B262 different mask in variant %s at head-prefix stage %d", name, step)
			}
			if step < 3 {
				var rotated *rlwe.Ciphertext
				if step == 2 {
					rotated, err = evaluator.RotateRowsNew(x)
				} else {
					rotated, err = evaluator.RotateColumnsNew(x, 2048<<step)
				}
				checkSignedCKKSError(t, err)
				checkSignedCKKSError(t, evaluator.Add(x, rotated, x))
			}
		}
		stage, res := b262Read(t, p, dec, enc, x, "residual", residualWord, 1, 1, false)
		result.Stages = append(result.Stages, stage)
		result.Residual, result.ResidualReplicas = b262FirstReplica(res, false)
		z, err := evaluator.MulNew(x, x)
		checkSignedCKKSError(t, err)
		stage, _ = b262Read(t, p, dec, enc, z, "square", squareWord, 1, 2, false)
		result.Stages = append(result.Stages, stage)
		y, err := evaluator.RelinearizeNew(z)
		checkSignedCKKSError(t, err)
		correction := qRing.NewPoly()
		qRing.Sub(y.Value[1], z.Value[1], correction)
		if j == 0 {
			baseBody, baseMask, baseC2, baseCorrection = *x.Value[0].CopyNew(), *z.Value[1].CopyNew(), *z.Value[2].CopyNew(), correction
		} else {
			out.Rectangle.Head++
			delta := b262CheckBody(t, qRing, x.Value[0], baseBody)
			out.Rectangle.Body++
			actual, want := qRing.NewPoly(), qRing.NewPoly()
			qRing.Sub(z.Value[1], baseMask, actual)
			qRing.MulCoeffsBarrett(x.Value[1], delta, want)
			qRing.MulScalar(want, 2*p.PlaintextModulus(), want)
			if !qRing.Equal(actual, want) || !qRing.Equal(z.Value[2], baseC2) {
				t.Fatal("B262 ordinary square mask difference or common degree-two component disagrees")
			}
			out.Rectangle.Square++
			if !qRing.Equal(correction, baseCorrection) {
				t.Fatal("B262 unequal high relinearization correction for the same degree-two component")
			}
			out.Rectangle.Relin++
		}
		stage, _ = b262Read(t, p, dec, enc, y, "relinearized_square", squareWord, 1, 1, false)
		result.Stages = append(result.Stages, stage)
		for _, poly := range y.Value {
			qRing.MulScalar(poly, 64, poly)
		}
		checkSignedCKKSError(t, evaluator.Add(y, b262Center, y))
		stage, _ = b262Read(t, p, dec, enc, y, "high_energy", energyWord, 1, 1, true)
		result.Stages = append(result.Stages, stage)
		low := bgv.NewCiphertext(p, 1, 0)
		checkSignedCKKSError(t, evaluator.Rescale(y, low))
		highMasks[j], lowMasks[j] = b262CheckDrop(t, p, y, low, j, &out.Rectangle)
		stage, energy := b262Read(t, p, dec, enc, low, "low_energy", energyWord, 0, 1, true)
		result.Stages = append(result.Stages, stage)
		result.Energy, result.EnergyReplicas = b262FirstReplica(energy, true)
		out.Variants[j] = result
	}
	b262CheckRectangle(t, highMasks, lowMasks, &out.Rectangle)
	for j, ct := range inputs {
		data, err := ct.MarshalBinary()
		checkSignedCKKSError(t, err)
		if fmt.Sprintf("%x", sha256.Sum256(data)) != out.Frames[j] {
			t.Fatal("B262 rectangle mutated an original request")
		}
	}
	return out
}

func TestBatch262NativeRoundedMask(t *testing.T) {
	path := os.Getenv("MOLLU_B262_RECEIPT")
	if path == "" {
		t.Skip("set the B262 fixture and a fresh native receipt path")
	}
	source := os.Getenv("MOLLU_B262_SOURCE")
	if len(source) != 40 || runtime.GOMAXPROCS(0) != 1 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2500MiB" {
		t.Fatal("B262 requires the scoped one-CPU correctness settings and source revision")
	}
	var fixture b262Fixture
	fixtureSHA := oddGapLoad(t, os.Getenv("MOLLU_B262_FIXTURE"), &fixture)
	if fixture.Schema != "mollu-b262-fixture/v1" || fixture.B219 != b219FixtureSHA || fixture.B170 != successorSHA || len(fixture.Rows) != b262Lanes {
		t.Fatal("B262 public fixture identity changed")
	}
	params := [2]bgv.Parameters{b262Params(t, b262Fields[0]), b262Params(t, b262Fields[1])}
	var draws [2]b262Draw
	for j := range draws {
		gen := rlwe.NewKeyGenerator(params[0])
		sk := gen.GenSecretKeyNew()
		bank, keys := b262Issue(t, params[0], gen, sk)
		draws[j].Index, draws[j].Keys = j, keys
		for i, p := range params {
			draws[j].Fields[i] = b262RunField(t, &fixture, p, sk, bank)
			t.Logf("draw %d, t=%d, mixed mask counts (-1,0,+1) %v", j, p.PlaintextModulus(), draws[j].Fields[i].Rectangle.Counts)
		}
	}
	b225WriteReceipt(t, path, map[string]any{"schema": "mollu-b262-native/v1", "source_revision": source,
		"fixture_sha256": fixtureSHA, "N": b262N, "ordered_q": [2]uint64{b262Q0, b262D},
		"p": b262P, "draws_count": len(draws), "draws": draws})
}
