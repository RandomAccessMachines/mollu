package quantized

import (
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"math"
	"math/big"
	"math/cmplx"
	"os"
	"runtime"
	"testing"

	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
)

type highCodePair struct {
	Bodies [2][]int64 `json:"bodies"`
	Masks  [3][]int64 `json:"masks"`
	Gain   [2]float64 `json:"gain"`
}

type highCodeFixture struct {
	Schema     string          `json:"schema"`
	Q          []uint64        `json:"q"`
	P          []uint64        `json:"p"`
	Secrets    [3][2][]int64   `json:"secrets"`
	Pairs      [2]highCodePair `json:"pairs"`
	HighScale  uint64          `json:"high_scale"`
	ValueScale uint64          `json:"value_scale"`
}

type highCodeTap struct {
	Mode                string  `json:"mode"`
	Pair                int     `json:"pair"`
	Lane                int     `json:"lane"`
	CenteredCoefficient string  `json:"centered_coefficient"`
	ActualMinusExact    string  `json:"actual_minus_exact"`
	AbsoluteError       float64 `json:"absolute_error"`
	MatchesGainGate     bool    `json:"matches_gain_gate"`
}

func highCodeRound(x int64, numerator, denominator *big.Int) *big.Int {
	v := new(big.Int).Mul(big.NewInt(x), numerator)
	z, remainder := new(big.Int), new(big.Int)
	z.DivMod(v, denominator, remainder)
	cmp := remainder.Lsh(remainder, 1).Cmp(denominator)
	if cmp > 0 || cmp == 0 && z.Bit(0) != 0 {
		z.Add(z, big.NewInt(1))
	}
	return z
}

func highCodeSetPoly(r *ring.Ring, words [2][]int64, numerator, denominator *big.Int, pol ring.Poly) {
	zero := new(big.Int)
	coefficients := make([]*big.Int, r.N())
	for i := range coefficients {
		coefficients[i] = zero
	}
	for lane, row := range words {
		for i, x := range row {
			coefficients[16*(2*i+lane)] = highCodeRound(x, numerator, denominator)
		}
	}
	r.SetCoefficientsBigint(coefficients, pol)
	r.NTT(pol, pol)
}

func highCodeExactTap(f highCodeFixture, pair, lane int, numerator, denominator, q *big.Int) *big.Int {
	packet := f.Pairs[pair]
	phase := highCodeRound(packet.Bodies[lane][0], numerator, denominator)
	for i, mask := range packet.Masks {
		for j, bit := range f.Secrets[i][lane] {
			if bit == 0 {
				continue
			}
			if j == 0 {
				phase.Sub(phase, highCodeRound(mask[0], numerator, denominator))
			} else {
				phase.Add(phase, highCodeRound(mask[len(mask)-j], numerator, denominator))
			}
		}
	}
	phase.Mod(phase, q)
	if phase.Cmp(new(big.Int).Rsh(new(big.Int).Set(q), 1)) > 0 {
		phase.Sub(phase, q)
	}
	return phase
}

func highCodeTransfer(t *testing.T, p ckks.Parameters, f highCodeFixture, pair int, mode string,
	numerator, denominator, q *big.Int, scale rlwe.Scale,
	bank [3]*rlwe.EvaluationKey, eval *ckks.Evaluator, decrypt *rlwe.Decryptor) []highCodeTap {
	t.Helper()
	r := p.RingQ()
	out := ckks.NewCiphertext(p, 1, 4)
	out.IsBatched, out.Scale = false, scale
	highCodeSetPoly(r, f.Pairs[pair].Bodies, numerator, denominator, out.Value[0])
	for i, row := range f.Pairs[pair].Masks {
		input := ckks.NewCiphertext(p, 1, 4)
		input.IsBatched, input.Scale = false, scale
		highCodeSetPoly(r, [2][]int64{row, nil}, numerator, denominator, input.Value[1])
		switched, err := eval.ApplyEvaluationKeyNew(input, bank[i])
		checkSignedCKKSError(t, err)
		for j, term := range switched.Value {
			r.Add(out.Value[j], term, out.Value[j])
		}
	}
	pt := decrypt.DecryptNew(out)
	r.INTT(pt.Value, pt.Value)
	coefficients := make([]*big.Int, p.N()/16)
	for i := range coefficients {
		coefficients[i] = new(big.Int)
	}
	r.PolyToBigintCentered(pt.Value, 16, coefficients)
	var taps []highCodeTap
	for lane := 0; lane < 2; lane++ {
		exact := highCodeExactTap(f, pair, lane, numerator, denominator, q)
		delta := new(big.Int).Sub(coefficients[lane], exact)
		realPhase := new(big.Float).SetPrec(256).SetInt(coefficients[lane])
		got, _ := realPhase.Quo(realPhase, &scale.Value).Float64()
		gainError := math.Abs(got - f.Pairs[pair].Gain[lane])
		if math.IsNaN(gainError) || math.IsInf(gainError, 0) {
			t.Fatal("decoded nonfinite phase")
		}
		taps = append(taps, highCodeTap{Mode: mode, Pair: pair, Lane: lane,
			CenteredCoefficient: coefficients[lane].String(), ActualMinusExact: delta.String(),
			AbsoluteError: gainError, MatchesGainGate: gainError <= 1.7e-6})
	}
	return taps
}

func highCodeConsumer(t *testing.T, p ckks.Parameters, eval *ckks.Evaluator, f highCodeFixture,
	key *rlwe.SecretKey, scale rlwe.Scale) map[string]float64 {
	t.Helper()
	enc, encKey := ckks.NewEncoder(p), rlwe.NewEncryptor(p, key)
	dec := rlwe.NewDecryptor(p, key)
	gains := []float64{f.Pairs[0].Gain[0], f.Pairs[0].Gain[1], f.Pairs[1].Gain[0], f.Pairs[1].Gain[1]}
	makeInput := func(values []float64, scale rlwe.Scale) *rlwe.Ciphertext {
		pt := ckks.NewPlaintext(p, 4)
		pt.LogDimensions.Cols, pt.Scale = 2, scale
		checkSignedCKKSError(t, enc.Encode(values, pt))
		ct, err := encKey.EncryptNew(pt)
		checkSignedCKKSError(t, err)
		return ct
	}
	maxError := func(ct *rlwe.Ciphertext, want []float64) float64 {
		values := make([]complex128, len(want))
		checkSignedCKKSError(t, enc.Decode(dec.DecryptNew(ct), values))
		r := 0.0
		for i, value := range values {
			d := cmplx.Abs(value - complex(want[i], 0))
			if math.IsNaN(d) || math.IsInf(d, 0) {
				t.Fatal("decoded nonfinite value")
			}
			r = max(r, d)
		}
		return r
	}
	input := makeInput(gains, scale)
	one := makeInput([]float64{1, 1, 1, 1}, rlwe.NewScale(f.ValueScale))
	wants := []float64{gains[0] * gains[0], gains[1] * gains[1], gains[2] * gains[2], gains[3] * gains[3]}
	square, err := eval.MulNew(input, input)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, eval.Rescale(square, square))
	weighted, err := eval.MulNew(input, one)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, eval.Rescale(weighted, weighted))

	constant := makeInput([]float64{0.5, 0.5, 0.5, 0.5}, scale)
	testConstant, err := eval.MulNew(constant, one)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, eval.Rescale(testConstant, testConstant))
	if square.Level() != 3 || weighted.Level() != 3 || testConstant.Level() != 3 {
		t.Fatal("consumer did not reach the required post-rescale level")
	}
	return map[string]float64{"gain_max_error": maxError(input, gains),
		"square_max_error": maxError(square, wants), "weighted_max_error": maxError(weighted, gains),
		"constant_weighted_max_error": maxError(testConstant, []float64{0.5, 0.5, 0.5, 0.5})}
}

func TestBatch200HighCodeReturn(t *testing.T) {
	inputPath, outputPath := os.Getenv("MOLLU_B200_FIXTURE"), os.Getenv("MOLLU_B200_RECEIPT")
	if inputPath == "" && outputPath == "" {
		t.Skip("requires a generated fixture and unused receipt path")
	}
	if inputPath == "" || outputPath == "" {
		t.Fatal("both B200 artifact paths are required")
	}
	var f highCodeFixture
	inputHash := oddGapLoad(t, inputPath, &f)
	if f.Schema != "mollu/batch-200/input/v1" || len(f.Q) != 5 || len(f.P) != 1 ||
		f.HighScale != 1<<48 || f.ValueScale != 1<<34 {
		t.Fatal("unexpected input basis or scale")
	}
	p, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{LogN: 14, Q: f.Q, P: f.P, LogDefaultScale: 34})
	checkSignedCKKSError(t, err)
	T := new(big.Int).Lsh(big.NewInt(1), 64)
	q := p.RingQ().Modulus()
	retag := rlwe.NewScale(q).Div(rlwe.NewScale(1 << 16))
	low := rlwe.NewScale(f.ValueScale)
	kg := rlwe.NewKeyGenerator(p)
	eval := ckks.NewEvaluator(p, nil)
	var report []map[string]any
	for range 2 {
		key := kg.GenSecretKeyNew()
		dec := rlwe.NewDecryptor(p, key)
		var bank [3]*rlwe.EvaluationKey
		var bytes [3]int64
		var hashes [3]string
		for r, lanes := range f.Secrets {
			s := make([]int64, p.N())
			for lane, row := range lanes {
				if len(row) != 512 {
					t.Fatal("expected a degree-512 source secret")
				}
				for i, bit := range row {
					if bit != 0 && bit != 1 {
						t.Fatal("source selector was outside its binary domain")
					}
					s[16*(2*i+lane)] = -bit
				}
			}
			bank[r] = kg.GenEvaluationKeyNew(packedRaiseKey(p, s), key)
			h := sha256.New()
			n, err := bank[r].WriteTo(h)
			checkSignedCKKSError(t, err)
			if n != int64(bank[r].BinarySize()) {
				t.Fatal("native key length differs from the serialized length")
			}
			bytes[r], hashes[r] = n, hex.EncodeToString(h.Sum(nil))
		}
		var taps []highCodeTap
		for _, mode := range []string{"ratio_preserving", "normalized_lift"} {
			num, den, scale := q, T, retag
			if mode == "normalized_lift" {
				num, den, scale = big.NewInt(1), big.NewInt(1<<14), low
			}
			for pair := range f.Pairs {
				taps = append(taps, highCodeTransfer(t, p, f, pair, mode, num, den, q, scale, bank, eval, dec)...)
			}
		}
		for _, tap := range taps {
			if tap.MatchesGainGate != (tap.Mode == "ratio_preserving") {
				t.Fatalf("unexpected protected transfer result at pair %d lane %d: %v", tap.Pair, tap.Lane, tap)
			}
		}
		highR := highCodeConsumer(t, p, eval, f, key, retag)
		lowR := highCodeConsumer(t, p, eval, f, key, low)
		if highR["gain_max_error"] > 1.7e-6 || lowR["gain_max_error"] > 1.7e-6 {
			t.Fatal("slot placement grant failed")
		}
		for _, name := range []string{"square_max_error", "weighted_max_error", "constant_weighted_max_error"} {
			if highR[name] < 0.2 || lowR[name] > .0005 {
				t.Fatalf("unexpected high/low consumer result for %s: %v / %v", name, highR, lowR)
			}
		}
		report = append(report, map[string]any{"switch_bank_bytes": bytes, "switch_bank_sha256": hashes, "transfers": taps,
			"consumer": map[string]any{"ratio_preserving": highR, "normalized_control": lowR}})
	}
	binary, err := os.Executable()
	checkSignedCKKSError(t, err)
	raw := map[string]any{"schema": "mollu/batch-200/native-scale/v1", "draws": report, "input_sha256": inputHash,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"binary_sha256": complexPanelFileHash(t, binary),
		"driver_sha256": complexPanelFileHash(t, "stories_b200_high_code_return_test.go")}
	w, err := os.OpenFile(outputPath, os.O_CREATE|os.O_WRONLY|os.O_EXCL, 0600)
	checkSignedCKKSError(t, err)
	j := json.NewEncoder(w)
	j.SetIndent("", "  ")
	checkSignedCKKSError(t, j.Encode(raw))
	checkSignedCKKSError(t, w.Close())
}
