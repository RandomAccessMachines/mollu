package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"slices"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/bgv"
)

type b214AttributionInput struct {
	ciphertext *rlwe.Ciphertext
	words      []int64
	noise      []int64
}

type b214WrongResidue struct {
	Feature  int    `json:"feature"`
	Argument int64  `json:"unwrapped_argument"`
	Quotient int64  `json:"wrap_quotient"`
	Actual   uint64 `json:"decoded_residue"`
	Expected uint64 `json:"expected_residue"`
}

type b214AttributionReadout struct {
	Maximum int64              `json:"max_abs_unwrapped_argument"`
	Wrapped int                `json:"wrapped_arguments"`
	Wrong   []b214WrongResidue `json:"incorrect_residues"`
}

type b214AttributionArm struct {
	BeforeRelin b214AttributionReadout `json:"before_relin"`
	AfterRelin  b214AttributionReadout `json:"after_relin"`
}

type b214AttributionPair struct {
	Field        uint64             `json:"field"`
	Draw         int                `json:"draw"`
	Channel      string             `json:"channel"`
	GainSHA      string             `json:"shared_gain_sha256"`
	ValueSHA     string             `json:"shared_value_sha256"`
	MeanSHA      string             `json:"shared_mean_sha256,omitempty"`
	RelinSHA     string             `json:"shared_relin_sha256"`
	RelinSize    int                `json:"shared_relin_serialized_bytes"`
	EarlyGainMax int64              `json:"max_abs_early_gain_error_selected_and_other_positions"`
	Early        b214AttributionArm `json:"early"`
	Late         b214AttributionArm `json:"late"`
}

func b214AttributionIssue(t *testing.T, high bgv.Parameters, enc *rlwe.Encryptor, dec *rlwe.Decryptor, words []int64, scale *big.Int) b214AttributionInput {
	t.Helper()
	ct := b214Issue(t, high, enc, words, scale)
	noise, _ := b214Noise(t, b214Phase(high, dec, ct), words, scale, rlwe.DefaultXe)
	return b214AttributionInput{ct, words, noise}
}

func b214AttributionEarlyLower(t *testing.T, low bgv.Parameters, dec *rlwe.Decryptor, input b214AttributionInput, secret []int64) (*rlwe.Ciphertext, []int64, int64) {
	t.Helper()
	out := bgv.NewCiphertext(low, 1, 0)
	*out.MetaData = *input.ciphertext.MetaData
	rq, rp := low.RingQ(), low.RingP()
	base := ring.NewBasisExtender(rq, rp)
	var rho [2][]int64
	for i, v := range input.ciphertext.Value {
		qLimb, pLimb := ring.Poly{Coeffs: v.Coeffs[:1]}, ring.Poly{Coeffs: v.Coeffs[1:]}
		base.ModDownQPtoQNTT(0, 0, qLimb, pLimb, out.Value[i])
		coeff := rp.NewPoly()
		rp.INTT(pLimb, coeff)
		rho[i] = make([]int64, b214N)
		for k, v := range coeff.Coeffs[0] {
			rho[i][k] = centeredPhaseWord(v, b214P)
		}
	}
	b214Metadata(t, out, low, 0, 1)
	outPhase := b214Phase(low, dec, out)
	q := big.NewInt(b214Q)
	tInv := new(big.Int).ModInverse(new(big.Int).SetUint64(low.PlaintextModulus()), q)
	err := make([]int64, b214N)
	var maximum int64
	for k := range err {
		adj := input.noise[k] - rho[0][k] - b214Coefficient(rho[1], secret, k)
		if adj%b214P != 0 {
			t.Fatalf("early lowering nonzero remainder at X^%d", k)
		}
		err[k] = adj / b214P
		maximum = max(maximum, b214Abs(err[k]))
		var phase big.Int
		phase.SetInt64(input.words[k]).Mul(&phase, tInv).Add(&phase, big.NewInt(err[k]))
		if phase.Sub(&phase, &outPhase[k]).Mod(&phase, q).Sign() != 0 {
			t.Fatalf("early lowering phase mismatch at X^%d", k)
		}
	}
	return out, err, maximum
}

func b214AttributionTensor(t *testing.T, params bgv.Parameters, g, d, m *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	out, err := bgv.NewEvaluator(params, nil).MulNew(g, d)
	if err != nil {
		t.Fatal(err)
	}
	b214Metadata(t, out, params, params.MaxLevel(), 2)
	if m != nil {
		for i, v := range m.Value {
			params.RingQ().Add(out.Value[i], v, out.Value[i])
		}
	}
	return out
}

func b214AttributionDecode(t *testing.T, low bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, phase []big.Int, expected, args []int64) b214AttributionReadout {
	t.Helper()
	note := b214AttributionReadout{Wrong: []b214WrongResidue{}}
	decoded := make([]uint64, b214N)
	if err := bgv.NewEncoder(low).Decode(dec.DecryptNew(ct), decoded); err != nil {
		t.Fatal(err)
	}
	modulus := low.PlaintextModulus()
	for f, arg := range args {
		k := b214Heads*f + b214Heads - 1
		unwrappedPhase := fieldJetResidue(arg, b214Q)
		if fieldJetResidue(phase[k].Int64()*int64(modulus), b214Q) != unwrappedPhase {
			t.Fatalf("attribution reference phase mismatch at degree %d, feature %d", ct.Degree(), f)
		}
		center := centeredPhaseWord(unwrappedPhase, b214Q)
		if fieldJetResidue(center, modulus) != decoded[k] {
			t.Fatalf("attribution reference decoder mismatch at degree %d, feature %d", ct.Degree(), f)
		}
		note.Maximum = max(note.Maximum, b214Abs(arg))
		quotient := (arg - center) / b214Q
		if quotient != 0 {
			note.Wrapped++
		}
		want := fieldJetResidue(expected[f], modulus)
		if decoded[k] != want {
			note.Wrong = append(note.Wrong, b214WrongResidue{f, arg, quotient, decoded[k], want})
		}
	}
	return note
}

func b214AttributionRead(t *testing.T, low bgv.Parameters, dec *rlwe.Decryptor, evaluator *bgv.Evaluator, ct *rlwe.Ciphertext, expected, args []int64) b214AttributionArm {
	t.Helper()
	before := b214Phase(low, dec, ct)
	control := b214AttributionDecode(t, low, dec, ct, before, expected, args)
	linear, err := evaluator.RelinearizeNew(ct)
	if err != nil {
		t.Fatal(err)
	}
	b214Metadata(t, linear, low, 0, 1)
	after := b214Phase(low, dec, linear)
	for f := range args {
		k := b214Heads*f + b214Heads - 1
		delta := centeredPhaseWord(fieldJetResidue(after[k].Int64()-before[k].Int64(), b214Q), b214Q)
		args[f] += int64(low.PlaintextModulus()) * delta
	}
	return b214AttributionArm{control, b214AttributionDecode(t, low, dec, linear, after, expected, args)}
}

func b214Attribution(t *testing.T, high, low bgv.Parameters, highDec, lowDec *rlwe.Decryptor, gain, value, mean b214AttributionInput, secret, expected []int64, rlk *rlwe.RelinearizationKey, pair *b214AttributionPair) {
	t.Helper()
	lateHigh := b214AttributionTensor(t, high, gain.ciphertext, value.ciphertext, mean.ciphertext)
	late, rho := b214Lower(t, low, lateHigh, &b214Sample{})

	gLow, eGain, maximum := b214AttributionEarlyLower(t, low, lowDec, gain, secret)
	pair.EarlyGainMax = maximum
	var mLow *rlwe.Ciphertext
	eMean := make([]int64, b214N)
	if mean.ciphertext != nil {
		mLow, eMean, _ = b214AttributionEarlyLower(t, low, lowDec, mean, secret)
	}
	dLow := bgv.NewCiphertext(low, 1, 0)
	*dLow.MetaData = *value.ciphertext.MetaData
	for i := range dLow.Value {
		copy(dLow.Value[i].Coeffs[0], value.ciphertext.Value[i].Coeffs[0])
	}
	b214Metadata(t, dLow, low, 0, 1)
	q := big.NewInt(b214Q)
	lowPhase := b214Phase(low, lowDec, dLow)
	for k, highPhase := range b214Phase(high, highDec, value.ciphertext) {
		if highPhase.Sub(&highPhase, &lowPhase[k]).Mod(&highPhase, q).Sign() != 0 {
			t.Fatalf("value prefix phase differs at X^%d", k)
		}
	}
	early := b214AttributionTensor(t, low, gLow, dLow, mLow)

	tPlain := int64(low.PlaintextModulus())
	squared, dNoisy := make([]int64, b214N), make([]int64, b214N)
	for k := range squared {
		squared[k] = b214Coefficient(secret, secret, k)
		dNoisy[k] = value.words[k] + tPlain*value.noise[k]
	}
	lateArgs, earlyArgs := make([]int64, b214Features), make([]int64, b214Features)
	for f, clean := range expected {
		k := b214Heads*f + b214Heads - 1
		correction := rho[0][k] + b214Coefficient(rho[1], secret, k) + b214Coefficient(rho[2], squared, k)
		adjusted := b214Coefficient(gain.noise, dNoisy, k) + mean.noise[k] - correction
		if adjusted%b214P != 0 {
			t.Fatalf("late lowering nonzero remainder at feature %d", f)
		}
		common := clean + tPlain*b214Coefficient(gain.words, value.noise, k)
		lateArgs[f] = common + tPlain*(adjusted/b214P)
		earlyArgs[f] = common + tPlain*(b214Coefficient(eGain, dNoisy, k)+eMean[k])
	}
	eval := bgv.NewEvaluator(low, rlwe.NewMemEvaluationKeySet(rlk))
	pair.Late = b214AttributionRead(t, low, lowDec, eval, late, expected, lateArgs)
	pair.Early = b214AttributionRead(t, low, lowDec, eval, early, expected, earlyArgs)
}

func TestBatch214PairedLoweringAttribution(t *testing.T) {
	path := os.Getenv("MOLLU_B214_FIXTURE")
	if path == "" {
		t.Skip("set MOLLU_B214_FIXTURE to the exact B214 fixture")
	}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var fix b214Fixture
	if err = json.Unmarshal(data, &fix); err != nil {
		t.Fatal(err)
	}
	if fix.Schema != "mollu/batch-214/delayed-coefficient-fold/v1" || fix.N != b214N || fix.Q != b214Q || fix.P != b214P || !slices.Equal(fix.Tokens, []int{259, 421}) || len(fix.Differences) != b214Features || len(fix.Means) != b214Features || len(fix.Cases) != 4 {
		t.Fatal("incompatible B214 fixture")
	}
	m, d, zero := make([]int64, b214N), make([]int64, b214N), make([]int64, b214N)
	for f, row := range fix.Differences {
		if len(row) != b214Heads {
			t.Fatal("incompatible B214 input feature")
		}
		k := b214Heads*f + b214Heads - 1
		m[k] = fix.Means[f]
		for h, x := range row {
			d[k-h] = x
		}
	}
	var pairs []*b214AttributionPair
	if dest := os.Getenv("MOLLU_B214_ATTRIBUTION_RECEIPT"); dest != "" {
		file, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
		if err != nil {
			t.Fatal(err)
		}
		bin, err := os.Executable()
		if err != nil {
			t.Fatal(err)
		}
		hash := complexPanelFileHash(t, bin)
		sourceHash := complexPanelFileHash(t, "stories_b214_attribution_test.go")
		t.Cleanup(func() {
			valid := !t.Failed() && len(pairs) == 12
			encoder := json.NewEncoder(file)
			encoder.SetIndent("", "  ")
			if err := encoder.Encode(map[string]any{
				"schema": "mollu/batch-214/prepared-lowering-attribution/v1", "diagnostic_complete": valid,
				"source_revision": os.Getenv("MOLLU_B214_SOURCE"), "go_test_source_sha256": sourceHash, "binary_sha256": hash,
				"fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)), "q": fix.Q, "p": fix.P, "n": fix.N,
				"go": runtime.Version(), "goarch": runtime.GOARCH, "goos": runtime.GOOS, "lattigo": "v6.2.0",
				"gaussian_sigma": rlwe.DefaultXe.Sigma, "gaussian_bound": rlwe.DefaultXe.Bound, "secret_weight": b214Weight, "pairs": pairs,
			}); err != nil {
				t.Error(err)
			}
			if err := file.Close(); err != nil {
				t.Error(err)
			}
		})
	}
	for i, field := range []uint64{40961, 50177} {
		cfg := bgv.ParametersLiteral{LogN: 9, Q: []uint64{b214Q, b214P}, PlaintextModulus: field, Xs: ring.Ternary{H: b214Weight}, Xe: rlwe.DefaultXe}
		high, err := bgv.NewParametersFromLiteral(cfg)
		if err != nil {
			t.Fatal(err)
		}
		cfg.Q, cfg.P = cfg.Q[:1], cfg.Q[1:]
		low, err := bgv.NewParametersFromLiteral(cfg)
		if err != nil {
			t.Fatal(err)
		}
		tInv := new(big.Int).ModInverse(new(big.Int).SetUint64(field), high.RingQ().ModulusAtLevel[1])
		pScaled := new(big.Int).Mul(tInv, big.NewInt(b214P))
		for draw := 0; draw < 3; draw++ {
			sk := rlwe.NewKeyGenerator(high).GenSecretKeyNew()
			s, weight := phaseSecret(t, high.RingQ().AtLevel(0), sk)
			skLow := packedRaiseKey(low, s)
			if weight != b214Weight || !slices.Equal(sk.Value.Q.Coeffs[0], skLow.Value.Q.Coeffs[0]) || !slices.Equal(sk.Value.Q.Coeffs[1], skLow.Value.P.Coeffs[0]) {
				t.Fatal("incompatible native value and relin secrets")
			}
			rlk := rlwe.NewKeyGenerator(low).GenRelinearizationKeyNew(skLow)
			keyBytes, err := rlk.MarshalBinary()
			if err != nil || len(keyBytes) != rlk.BinarySize() {
				t.Fatalf("unexpected relin serialization: %v", err)
			}
			enc := rlwe.NewEncryptor(high, sk)
			highDec, lowDec := rlwe.NewDecryptor(high, sk), rlwe.NewDecryptor(low, skLow)
			value := b214AttributionIssue(t, high, enc, highDec, d, tInv)
			valueHash := b214CiphertextHash(t, value.ciphertext)
			for c, role := range []string{"high", "fine"} {
				entry := fix.Cases[2*i+c]
				if entry.Field != field || entry.Channel != role || len(entry.Gain) != b214Heads || len(entry.Numerators) != b214Features {
					t.Fatal("incompatible B214 attribution field or channel")
				}
				j := make([]int64, b214N)
				copy(j, entry.Gain)
				gain := b214AttributionIssue(t, high, enc, highDec, j, pScaled)
				mean := b214AttributionInput{words: zero, noise: zero}
				pair := &b214AttributionPair{Field: field, Draw: draw, Channel: role, ValueSHA: valueHash, GainSHA: b214CiphertextHash(t, gain.ciphertext), RelinSHA: fmt.Sprintf("%x", sha256.Sum256(keyBytes)), RelinSize: len(keyBytes)}
				if role == "high" {
					mean = b214AttributionIssue(t, high, enc, highDec, m, pScaled)
					pair.MeanSHA = b214CiphertextHash(t, mean.ciphertext)
				}
				pairs = append(pairs, pair)
				b214Attribution(t, high, low, highDec, lowDec, gain, value, mean, s, entry.Numerators, rlk, pair)
				if b214CiphertextHash(t, value.ciphertext) != valueHash || b214CiphertextHash(t, gain.ciphertext) != pair.GainSHA || (mean.ciphertext != nil && b214CiphertextHash(t, mean.ciphertext) != pair.MeanSHA) {
					t.Fatal("attribution inputs were mutated")
				}
			}
		}
	}
}
