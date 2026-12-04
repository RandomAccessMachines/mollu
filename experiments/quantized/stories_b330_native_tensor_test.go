package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

const b330N, b330T = 8192, 8899605430273

var b330Q = []uint64{17592185438209, 144115188075134977}
var b330P = []uint64{65537}
var b330Folds = []int{32, 64, 128, 256, 512, 1024}

type b330Stage struct {
	Name             string    `json:"name"`
	Level            int       `json:"level"`
	Degree           int       `json:"degree"`
	Scale            uint64    `json:"scale_mod_t"`
	Lanes            int       `json:"lanes"`
	WrongLanes       int       `json:"wrong_lanes"`
	WrongPhaseCoeffs int       `json:"wrong_phase_coefficients_mod_t"`
	FirstWrong       *[]uint64 `json:"first_wrong_lane"`
	Peak             string    `json:"centered_t_phase_peak"`
	FieldDigest      string    `json:"field_sha256"`
}

type b330Tensor struct {
	p   bgv.Parameters
	enc *bgv.Encoder
	dec *rlwe.Decryptor
	ev  *bgv.Evaluator
}

func b330Round(word int64, shift uint) int64 {
	base := int64(1) << shift
	q := word >> shift
	r := word - q*base
	if 2*r > base || 2*r == base && q&1 != 0 {
		q++
	}
	return q
}

func b330Residue(word int64) uint64 {
	word %= b330T
	if word < 0 {
		word += b330T
	}
	return uint64(word)
}

func b330Multiply(a, b []uint64) []uint64 {
	out := make([]uint64, len(a))
	for i := range out {
		out[i] = b219ModProduct(a[i], b[i], b330T)
	}
	return out
}

func b330Add(a, b []uint64) []uint64 {
	out := make([]uint64, len(a))
	for i := range out {
		out[i] = (a[i] + b[i]) % b330T
	}
	return out
}

func b330Rotate(a []uint64, step int) []uint64 {
	out := make([]uint64, len(a))
	half := len(a) / 2
	for i := range out {
		j := (i+step)%half + i/half*half
		if step == 0 {
			j = (i + half) % len(a)
		}
		out[i] = a[j]
	}
	return out
}

type b330FactorWords struct {
	Gain [2][]uint64
	Bias []uint64
}

func b330FixtureWords(rows []b219Query) ([3]b330FactorWords, [2][]uint64) {
	var roles [3]b330FactorWords
	var d [2][]uint64
	for j := range d {
		d[j] = make([]uint64, b330N)
	}
	for i := range roles {
		for j := range roles[i].Gain {
			roles[i].Gain[j] = make([]uint64, b330N)
		}
		roles[i].Bias = make([]uint64, b330N)
	}
	for i := range b330N {
		q, f := i%32, (i%2048)/32
		row := rows[q]
		o := row.Mean[f] + (row.Skip[f] << 17)
		u, v := b330Round(o, 6), b330Round(o, 13)
		for k, value := range [3]int64{u, v, u - 64*v} {
			roles[k].Bias[i] = b330Residue(value)
		}
		for j := range d {
			head := 4*(i/4096) + 2*j + (i%4096)/2048
			g := (row.Gain[0][head] << 16) + row.Gain[1][head]
			up, low := b330Round(g, 22), b330Round(g, 29)
			d[j][i] = b330Residue(row.Differences[f][head])
			for k, value := range [3]int64{up, low, up - 64*low} {
				roles[k].Gain[j][i] = b330Residue(value)
			}
		}
	}
	return roles, d
}

func (b b330Tensor) phase(pt *rlwe.Plaintext) []*big.Int {
	r := b.p.RingQ().AtLevel(pt.Level())
	poly := r.NewPoly()
	r.INTT(pt.Value, poly)
	r.MulScalar(poly, b330T, poly)
	words := make([]*big.Int, b330N)
	for i := range words {
		words[i] = new(big.Int)
	}
	r.PolyToBigint(poly, 1, words)
	Q := r.ModulusAtLevel[pt.Level()]
	half := new(big.Int).Rsh(new(big.Int).Set(Q), 1)
	for _, w := range words {
		if w.Cmp(half) > 0 {
			w.Sub(w, Q)
		}
	}
	return words
}

func (b b330Tensor) check(t *testing.T, history *[]b330Stage, label string, ct *rlwe.Ciphertext, want []uint64,
	level, degree int, scale uint64,
) {
	t.Helper()
	if ct.N() != b330N || ct.Level() != level || ct.Degree() != degree ||
		!ct.IsNTT || !ct.IsBatched || ct.IsMontgomery || ct.LogDimensions != b.p.LogMaxDimensions() ||
		!ct.Scale.Equal(b.p.NewScale(scale)) {
		t.Fatalf("%s metadata differs: N=%d level=%d degree=%d scale=%d meta=%+v", label, ct.N(), ct.Level(),
			ct.Degree(), ct.Scale.Uint64(), ct.MetaData)
	}
	s := b330Stage{Name: label, Level: level, Degree: degree, Scale: scale, Lanes: b330N}
	pt := b.dec.DecryptNew(ct)
	got := make([]uint64, b330N)
	checkSignedCKKSError(t, b.enc.Decode(pt, got))
	control := bgv.NewPlaintext(b.p, level)
	control.Scale = b.p.NewScale(scale)
	checkSignedCKKSError(t, b.enc.Encode(want, control))
	actual, target := b.phase(pt), b.phase(control)
	peak, mod, tmp := new(big.Int), big.NewInt(b330T), new(big.Int)
	digestWords := make([]int64, len(got))
	for i := range got {
		digestWords[i] = int64(got[i])
		if got[i] != want[i] {
			s.WrongLanes++
			if s.FirstWrong == nil {
				first := []uint64{uint64(i), got[i], want[i]}
				s.FirstWrong = &first
			}
		}
		if tmp.Abs(actual[i]).Cmp(peak) > 0 {
			peak.Set(tmp)
		}
		if tmp.Sub(actual[i], target[i]).Mod(tmp, mod).Sign() != 0 {
			s.WrongPhaseCoeffs++
		}
	}
	if (s.WrongLanes == 0) != (s.WrongPhaseCoeffs == 0) {
		t.Fatalf("%s phase and lane correctness disagree: %d vs %d", label, s.WrongPhaseCoeffs, s.WrongLanes)
	}
	s.Peak, s.FieldDigest = peak.String(), b219Words(digestWords)
	*history = append(*history, s)
}

func (b b330Tensor) product(t *testing.T, a, c *rlwe.Ciphertext, invariant bool) *rlwe.Ciphertext {
	t.Helper()
	var out *rlwe.Ciphertext
	var err error
	if invariant {
		out, err = b.ev.MulScaleInvariantNew(a, c)
	} else {
		out, err = b.ev.MulNew(a, c)
	}
	checkSignedCKKSError(t, err)
	return out
}

func (b b330Tensor) fold(t *testing.T, ct *rlwe.Ciphertext, step int) *rlwe.Ciphertext {
	t.Helper()
	var rotated *rlwe.Ciphertext
	var err error
	if step == 0 {
		rotated, err = b.ev.RotateRowsNew(ct)
	} else {
		rotated, err = b.ev.RotateColumnsNew(ct, step)
	}
	checkSignedCKKSError(t, err)
	out, err := b.ev.AddNew(ct, rotated)
	checkSignedCKKSError(t, err)
	return out
}

func (b b330Tensor) drop(t *testing.T, ct *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	out := bgv.NewCiphertext(b.p, ct.Degree(), 0)
	checkSignedCKKSError(t, b.ev.Rescale(ct, out))
	return out
}

type b330Run struct {
	Name       string      `json:"name"`
	Stages     []b330Stage `json:"stages"`
	Low        []b330Stage `json:"drop_then_fold"`
	High       []b330Stage `json:"fold_then_drop"`
	FirstWrong string      `json:"first_wrong_common_stage"`
	LowWrong   string      `json:"first_wrong_low_path_stage"`
	HighWrong  string      `json:"first_wrong_high_path_stage"`
}

func b330FirstWrong(records []b330Stage) string {
	for _, stage := range records {
		if stage.WrongLanes != 0 {
			return stage.Name
		}
	}
	return ""
}

func b330ResidueWordReferences(roles [3]b330FactorWords, differences [2][]uint64) [3][]uint64 {
	var out [3][]uint64
	for k, r := range roles {
		x := b330Add(b330Multiply(r.Gain[0], differences[0]), b330Multiply(r.Gain[1], differences[1]))
		x = b330Add(x, b330Rotate(x, 2048))
		x = b330Add(x, b330Rotate(x, 0))
		out[k] = b330Add(x, r.Bias)
	}
	return out
}

func TestStoriesB330NativeTensor(t *testing.T) {
	path := os.Getenv("MOLLU_B330_FIXTURE")
	if path == "" {
		t.Skip("set MOLLU_B330_FIXTURE with the B219 prepared fixture")
	}
	var fixture b219Fixture
	if oddGapLoad(t, path, &fixture) != b219FixtureSHA || len(fixture.Rows) != 32 {
		t.Fatal("B330 fixture changed")
	}
	p, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{
		LogN: 13, Q: b330Q, P: b330P, PlaintextModulus: b330T, Xs: rlwe.DefaultXs, Xe: rlwe.DefaultXe,
	})
	checkSignedCKKSError(t, err)
	if p.MaxSlots() != b330N || p.MaxLevel() != 1 {
		t.Fatal("unexpected frozen parameter shape")
	}
	qModT := b219ModProduct(b330Q[0]%b330T, b330Q[1]%b330T, b330T)
	sInv := ring.ModExp(b330T-qModT, b330T-2, b330T)
	dropInv := ring.ModExp(b330Q[1]%b330T, b330T-2, b330T)
	if sInv == 0 || sInv != bgv.MulScaleInvariant(p, p.NewScale(1), p.NewScale(1), 1).Uint64() {
		t.Fatal("wrong invariant scale")
	}
	gal := []uint64{p.GaloisElement(2048), p.GaloisElementForRowRotation()}
	for _, step := range b330Folds {
		gal = append(gal, p.GaloisElement(step))
	}
	var qMul []uint64
	for _, r := range p.RingQMul().SubRings {
		qMul = append(qMul, r.Modulus)
	}
	roles, differences := b330FixtureWords(fixture.Rows)
	refs := b330ResidueWordReferences(roles, differences)
	type drawReceipt struct {
		InputDigest [3][2]string `json:"realized_gain_sha256"`
		DiffDigest  [2]string    `json:"realized_difference_sha256"`
		BiasDigest  [3][2]string `json:"realized_offset_sha256"`
		KeyBytes    int          `json:"expanded_bank_binary_size"`
		InputStages []b330Stage  `json:"input_stages"`
		Arms        []b330Run    `json:"arms"`
	}
	draws := make([]drawReceipt, 2)
	for draw := range draws {
		r := &draws[draw]
		gen := rlwe.NewKeyGenerator(p)
		sk := gen.GenSecretKeyNew()
		bank := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), gen.GenGaloisKeysNew(gal, sk)...)
		r.KeyBytes = bank.BinarySize()
		encryptor := rlwe.NewEncryptor(p, sk)
		b := b330Tensor{p, bgv.NewEncoder(p), rlwe.NewDecryptor(p, sk), bgv.NewEvaluator(p, bank)}
		issue := func(label string, words []uint64, scale uint64) (*rlwe.Ciphertext, string) {
			pt := bgv.NewPlaintext(p, 1)
			pt.Scale = p.NewScale(scale)
			checkSignedCKKSError(t, b.enc.Encode(words, pt))
			ct, err := encryptor.EncryptNew(pt)
			checkSignedCKKSError(t, err)
			b.check(t, &r.InputStages, label, ct, words, 1, 1, scale)
			if r.InputStages[len(r.InputStages)-1].WrongLanes != 0 {
				t.Fatalf("invalid initial encryption at %s", label)
			}
			buf, err := ct.MarshalBinary()
			checkSignedCKKSError(t, err)
			return ct, fmt.Sprintf("%x", sha256.Sum256(buf))
		}
		var gain, bias [3][2]*rlwe.Ciphertext
		var diff [2]*rlwe.Ciphertext
		for j, d := range differences {
			diff[j], r.DiffDigest[j] = issue(fmt.Sprintf("difference/%d", j), d, 1)
		}
		for k, role := range roles {
			for j, scale := range []uint64{1, sInv} {
				gain[k][j], r.InputDigest[k][j] = issue(fmt.Sprintf("gain/%d/%d", k, j), role.Gain[j], 1)
				bias[k][j], r.BiasDigest[k][j] = issue(fmt.Sprintf("offset/%d/%d", k, j), role.Bias, scale)
			}
		}
		for _, config := range []struct {
			name          string
			first, second bool
		}{{"ordinary/ordinary", false, false}, {"invariant/ordinary", true, false}, {"invariant/invariant", true, true}} {
			rec := b330Run{Name: config.name}
			scales := []uint64{1, sInv}
			idx := 0
			if config.first {
				idx = 1
			}
			scale := scales[idx]
			var parents [3]*rlwe.Ciphertext
			for k, words := range roles {
				var raw [2]*rlwe.Ciphertext
				var target [2][]uint64
				for j := range diff {
					raw[j] = b.product(t, gain[k][j], diff[j], config.first)
					target[j] = b330Multiply(words.Gain[j], differences[j])
					b.check(t, &rec.Stages, fmt.Sprintf("first_tensor/%d/%d", k, j), raw[j], target[j], 1, 2, scale)
				}
				x, err := b.ev.AddNew(raw[0], raw[1])
				checkSignedCKKSError(t, err)
				y, err := b.ev.RelinearizeNew(x)
				checkSignedCKKSError(t, err)
				want := b330Add(target[0], target[1])
				b.check(t, &rec.Stages, fmt.Sprintf("relin/%d", k), y, want, 1, 1, scale)
				for _, step := range []int{2048, 0} {
					y = b.fold(t, y, step)
					want = b330Add(want, b330Rotate(want, step))
					b.check(t, &rec.Stages, fmt.Sprintf("head_fold/%d/%d", k, step), y, want, 1, 1, scale)
				}
				parents[k], err = b.ev.AddNew(y, bias[k][idx])
				checkSignedCKKSError(t, err)
				b.check(t, &rec.Stages, fmt.Sprintf("residual/%d", k), parents[k], refs[k], 1, 1, scale)
			}
			s := b219ModProduct(scale, scale, b330T)
			if config.second {
				s = b219ModProduct(s, sInv, b330T)
			}
			toCheck := b.product(t, parents[1], parents[2], config.second)
			target := b330Multiply(refs[1], refs[2])
			b.check(t, &rec.Stages, "cross_tensor", toCheck, target, 1, 2, s)
			cross, err := b.ev.RelinearizeNew(toCheck)
			checkSignedCKKSError(t, err)
			b.check(t, &rec.Stages, "cross_relin", cross, target, 1, 1, s)
			lowScale := b219ModProduct(s, dropInv, b330T)
			low, high := b.drop(t, cross), cross
			b.check(t, &rec.Low, "low_initial_drop", low, target, 0, 1, lowScale)
			for _, step := range b330Folds {
				low, high = b.fold(t, low, step), b.fold(t, high, step)
				target = b330Add(target, b330Rotate(target, step))
				b.check(t, &rec.Low, fmt.Sprintf("low_fold/%d", step), low, target, 0, 1, lowScale)
				b.check(t, &rec.High, fmt.Sprintf("high_fold/%d", step), high, target, 1, 1, s)
			}
			b.check(t, &rec.High, "high_final_drop", b.drop(t, high), target, 0, 1, lowScale)
			rec.FirstWrong, rec.LowWrong, rec.HighWrong = b330FirstWrong(rec.Stages), b330FirstWrong(rec.Low), b330FirstWrong(rec.High)
			r.Arms = append(r.Arms, rec)
		}
	}
	out := map[string]any{"schema": "mollu/batch-330/native-tensor/v1", "q": p.Q(), "p": p.P(), "t": b330T, "n": b330N,
		"ring_qmul": qMul, "xs": p.Xs(), "xe": p.Xe(), "galois_elements": gal, "lattigo": "v6.2.0",
		"invariant_scale_factor": sInv, "drop_scale_factor": dropInv, "fixture_sha256": b219FixtureSHA,
		"source_revision": os.Getenv("MOLLU_B330_SOURCE"), "go": runtime.Version(), "platform": runtime.GOOS + "/" + runtime.GOARCH, "draws": draws}
	data, err := json.MarshalIndent(out, "", "  ")
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, os.WriteFile(os.Getenv("MOLLU_B330_OUT"), append(data, '\n'), 0o600))
}
