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

const (
	b214N        = 512
	b214Heads    = 8
	b214Features = b214N / b214Heads
	b214Weight   = 32
	b214Q        = 87961108481
	b214P        = 4503599627763713
)

type b214Case struct {
	Field      uint64  `json:"field"`
	Channel    string  `json:"channel"`
	Gain       []int64 `json:"centered_gain_indices"`
	Numerators []int64 `json:"exact_selected_numerators"`
}

type b214Fixture struct {
	Schema      string     `json:"schema"`
	Tokens      []int      `json:"tokens"`
	N           int        `json:"n"`
	Q           uint64     `json:"q"`
	P           uint64     `json:"p"`
	Differences [][]int64  `json:"F13_differences_feature_major"`
	Means       []int64    `json:"F30_mean_numerators"`
	Cases       []b214Case `json:"cases"`
}

type b214Sample struct {
	Field                    uint64 `json:"field"`
	Draw                     int    `json:"draw"`
	Channel                  string `json:"channel"`
	ValueHash                string `json:"shared_value_ciphertext_sha256"`
	DegreeBeforeLowering     int    `json:"degree_before_lowering"`
	DegreeAfterRelin         int    `json:"degree_after_relin"`
	RelinKeyBytes            int    `json:"relin_key_serialized_bytes"`
	ExactQuotientCoordinates int    `json:"exact_component_quotient_coordinates"`
	ExactSelectedPhases      int    `json:"exact_selected_phase_pairs"`
	MaxValueError            int64  `json:"max_abs_native_value_error"`
	MaxGainError             int64  `json:"max_abs_native_gain_error"`
	MaxMeanError             int64  `json:"max_abs_native_mean_error"`
	MaxFinalLocalError       int64  `json:"max_abs_final_local_coefficient_error"`
	MaxRelinError            int64  `json:"max_abs_relin_coefficient_error"`
	MaxDecoderBeforeRelin    int64  `json:"max_abs_decoder_argument_before_relin"`
	MaxDecoderAfterRelin     int64  `json:"max_abs_decoder_argument_after_relin"`
	WrappedBeforeRelin       int    `json:"wrapped_decoder_arguments_before_relin"`
	WrappedAfterRelin        int    `json:"wrapped_decoder_arguments_after_relin"`
	CorrectDecodedBefore     int    `json:"correct_decoded_before_relin"`
	CorrectDecodedAfter      int    `json:"correct_decoded_after_relin"`
}

func b214Abs(x int64) int64 {
	return max(x, -x)
}

// b214Coefficient is a single signed integer negacyclic coefficient. The
// callers use short gain, error or Hamming-32 secret polynomials. Even the
// largest convolution of a centered P remainder with s² is bounded by
// 32²(P−1)/2; the sum over degrees zero through two fits in int64.
func b214Coefficient(a, b []int64, k int) (value int64) {
	for i, x := range a {
		if i <= k {
			value += x * b[k-i]
		} else {
			value -= x * b[b214N+k-i]
		}
	}
	return
}

func b214CiphertextHash(t *testing.T, ct *rlwe.Ciphertext) string {
	t.Helper()
	data, err := ct.MarshalBinary()
	if err != nil {
		t.Fatal(err)
	}
	return fmt.Sprintf("%x", sha256.Sum256(data))
}

func b214Metadata(t *testing.T, c *rlwe.Ciphertext, p bgv.Parameters, level, degree int) {
	t.Helper()
	if c.N() != b214N || c.Level() != level || c.Degree() != degree || !c.IsNTT || c.IsMontgomery || c.IsBatched || !c.Scale.Equal(p.DefaultScale()) || c.LogDimensions != p.LogMaxDimensions() {
		t.Fatalf("unexpected coefficient-domain ciphertext metadata at level %d, degree %d", level, degree)
	}
}

func b214Issue(t *testing.T, p bgv.Parameters, enc *rlwe.Encryptor, words []int64, multiplier *big.Int) *rlwe.Ciphertext {
	t.Helper()
	pt := bgv.NewPlaintext(p, 1)
	pt.IsBatched = false
	r := p.RingQ()
	packedRaiseCentered(r, words, pt.Value)
	r.MulScalarBigint(pt.Value, multiplier, pt.Value)
	ct, err := enc.EncryptNew(pt)
	if err != nil {
		t.Fatal(err)
	}
	b214Metadata(t, ct, p, 1, 1)
	for _, mask := range ct.Value[1].Coeffs {
		if !slices.ContainsFunc(mask, func(x uint64) bool { return x != 0 }) {
			t.Fatal("encryption did not sample a mask on both high-basis limbs")
		}
	}
	return ct
}

func b214Phase(p bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext) []big.Int {
	coeff := dec.DecryptNew(ct).Value
	p.RingQ().AtLevel(ct.Level()).INTT(coeff, coeff)
	phase := make([]big.Int, b214N)
	q, extra := big.NewInt(b214Q), big.NewInt(b214P)
	qInv := new(big.Int).ModInverse(q, extra)
	modulus := new(big.Int).Set(q)
	if ct.Level() == 1 {
		modulus.Mul(modulus, extra)
	}
	half := new(big.Int).Rsh(new(big.Int).Set(modulus), 1)
	for i := range phase {
		phase[i].SetUint64(coeff.Coeffs[0][i])
		if ct.Level() == 1 {
			// x = x_q + q*((x_P−x_q)q⁻¹ mod P).
			var k big.Int
			k.SetUint64(coeff.Coeffs[1][i]).Sub(&k, &phase[i])
			k.Mul(&k, qInv).Mod(&k, extra).Mul(&k, q)
			phase[i].Add(&phase[i], &k)
		}
		if phase[i].Cmp(half) > 0 {
			phase[i].Sub(&phase[i], modulus)
		}
	}
	return phase
}

func b214Noise(t *testing.T, phase []big.Int, words []int64, scalar *big.Int, gaussian ring.DiscreteGaussian) ([]int64, int64) {
	t.Helper()
	modulus := new(big.Int).Mul(big.NewInt(b214Q), big.NewInt(b214P))
	half := new(big.Int).Rsh(new(big.Int).Set(modulus), 1)
	noise := make([]int64, b214N)
	var delta big.Int
	var peak int64
	for i, word := range words {
		delta.SetInt64(word).Mul(&delta, scalar)
		delta.Sub(&phase[i], &delta).Mod(&delta, modulus)
		if delta.Cmp(half) > 0 {
			delta.Sub(&delta, modulus)
		}
		if !delta.IsInt64() || b214Abs(delta.Int64()) > int64(gaussian.Bound) {
			t.Fatalf("high-basis signal/representation mismatch at coefficient %d: masked residual %v", i, &delta)
		}
		noise[i] = delta.Int64()
		peak = max(peak, b214Abs(noise[i]))
	}
	return noise, peak
}

func b214Lower(t *testing.T, low bgv.Parameters, high *rlwe.Ciphertext, note *b214Sample) (*rlwe.Ciphertext, [][]int64) {
	t.Helper()
	rq, rp := low.RingQ(), low.RingP()
	base := ring.NewBasisExtender(rq, rp)
	lowered := bgv.NewCiphertext(low, 2, 0)
	*lowered.MetaData = *high.MetaData
	remainders := make([][]int64, 3)
	qInv := new(big.Int).ModInverse(big.NewInt(b214P), big.NewInt(b214Q))
	for i, poly := range high.Value {
		qLimb := ring.Poly{Coeffs: [][]uint64{poly.Coeffs[0]}}
		pLimb := ring.Poly{Coeffs: [][]uint64{poly.Coeffs[1]}}
		base.ModDownQPtoQNTT(0, 0, qLimb, pLimb, lowered.Value[i])
		qCoeff, pCoeff, outCoeff := rq.NewPoly(), rp.NewPoly(), rq.NewPoly()
		rq.INTT(qLimb, qCoeff)
		rp.INTT(pLimb, pCoeff)
		rq.INTT(lowered.Value[i], outCoeff)
		remainders[i] = make([]int64, b214N)
		for k, value := range pCoeff.Coeffs[0] {
			rho := centeredPhaseWord(value, b214P)
			remainders[i][k] = rho
			var numerator big.Int
			numerator.SetUint64(qCoeff.Coeffs[0][k]).Sub(&numerator, big.NewInt(rho))
			numerator.Mul(&numerator, qInv).Mod(&numerator, big.NewInt(b214Q))
			if numerator.Uint64() != outCoeff.Coeffs[0][k] {
				t.Fatalf("lowering mismatch at component %d coefficient %d", i, k)
			}
			note.ExactQuotientCoordinates++
		}
	}
	b214Metadata(t, lowered, low, 0, 2)
	return lowered, remainders
}

func b214CheckDecode(t *testing.T, low bgv.Parameters, dec *rlwe.Decryptor, ct *rlwe.Ciphertext, ideal, arguments []int64, trusted []big.Int) (correct, wrapped int, maxArgument int64) {
	t.Helper()
	decoder := bgv.NewEncoder(low)
	decoded := make([]uint64, b214N)
	if err := decoder.Decode(dec.DecryptNew(ct), decoded); err != nil {
		t.Fatal(err)
	}
	for f, expected := range ideal {
		k := b214Heads*f + b214Heads - 1
		arg := arguments[f]
		maxArgument = max(maxArgument, b214Abs(arg))
		if b214Abs(arg) > b214Q/2 {
			wrapped++
		}
		if fieldJetResidue(arg, b214Q) != fieldJetResidue(trusted[k].Int64()*int64(low.PlaintextModulus()), b214Q) {
			t.Fatalf("decoder argument disagrees with phase at degree %d feature %d", ct.Degree(), f)
		}
		if decoded[k] != fieldJetResidue(centeredPhaseWord(fieldJetResidue(arg, b214Q), b214Q), low.PlaintextModulus()) {
			t.Fatalf("backend decoder disagrees with exact centering at degree %d feature %d", ct.Degree(), f)
		}
		if decoded[k] == fieldJetResidue(expected, low.PlaintextModulus()) {
			correct++
		} else {
			t.Errorf("decode mismatch at degree %d feature %d: got %d, want %d", ct.Degree(), f, decoded[k], fieldJetResidue(expected, low.PlaintextModulus()))
		}
	}
	return
}

func b214Fold(t *testing.T, high, low bgv.Parameters, highDec, lowDec *rlwe.Decryptor, g, d, mean *rlwe.Ciphertext, j, value, meanWords, noiseG, noiseD, noiseMean, secret []int64, expected []int64, rlk *rlwe.RelinearizationKey, note *b214Sample) {
	t.Helper()
	ct, err := bgv.NewEvaluator(high, nil).MulNew(g, d)
	if err != nil {
		t.Fatal(err)
	}
	b214Metadata(t, ct, high, 1, 2)
	note.DegreeBeforeLowering = ct.Degree()
	if mean != nil {
		for i, v := range mean.Value {
			high.RingQ().Add(ct.Value[i], v, ct.Value[i])
		}
	}
	lowered, rho := b214Lower(t, low, ct, note)
	highPhase := b214Phase(high, highDec, ct)
	lowPhase := b214Phase(low, lowDec, lowered)
	secretSquared := make([]int64, b214N)
	for k := range secretSquared {
		secretSquared[k] = b214Coefficient(secret, secret, k)
	}
	tPlain := int64(high.PlaintextModulus())
	weightedD := make([]int64, b214N)
	for i := range value {
		weightedD[i] = value[i] + tPlain*noiseD[i]
	}
	q, p := big.NewInt(b214Q), big.NewInt(b214P)
	qP := new(big.Int).Mul(q, p)
	tInv := new(big.Int).ModInverse(big.NewInt(tPlain), qP)
	decodeArguments := make([]int64, b214Features)
	for f, numerator := range expected {
		k := b214Heads*f + b214Heads - 1
		if b214Coefficient(j, value, k)+meanWords[k] != numerator {
			t.Fatalf("oracle packing mismatch at feature %d", f)
		}
		weightedValueNoise := b214Coefficient(j, noiseD, k)
		late := b214Coefficient(noiseG, weightedD, k) + noiseMean[k]
		var intended, pre, difference big.Int
		intended.SetInt64(numerator).Mul(&intended, tInv).Add(&intended, big.NewInt(weightedValueNoise))
		pre.Mul(&intended, p).Add(&pre, big.NewInt(late))
		if difference.Sub(&pre, &highPhase[k]).Mod(&difference, qP).Sign() != 0 {
			t.Fatalf("pre-lowering tensor phase mismatch at feature %d", f)
		}
		correction := rho[0][k] + b214Coefficient(rho[1], secret, k) + b214Coefficient(rho[2], secretSquared, k)
		local := late - correction
		if local%b214P != 0 {
			t.Fatalf("nonzero final lowering remainder at feature %d", f)
		}
		local /= b214P
		note.MaxFinalLocalError = max(note.MaxFinalLocalError, b214Abs(local))
		intended.Add(&intended, big.NewInt(local))
		if difference.Sub(&intended, &lowPhase[k]).Mod(&difference, q).Sign() != 0 {
			t.Fatalf("post-lowering phase mismatch at feature %d", f)
		}
		decodeArguments[f] = numerator + tPlain*(weightedValueNoise+local)
		note.ExactSelectedPhases++
	}
	note.CorrectDecodedBefore, note.WrappedBeforeRelin, note.MaxDecoderBeforeRelin = b214CheckDecode(t, low, lowDec, lowered, expected, decodeArguments, lowPhase)
	linear, err := bgv.NewEvaluator(low, rlwe.NewMemEvaluationKeySet(rlk)).RelinearizeNew(lowered)
	if err != nil {
		t.Fatal(err)
	}
	b214Metadata(t, linear, low, 0, 1)
	note.DegreeAfterRelin = linear.Degree()
	linearPhase := b214Phase(low, lowDec, linear)
	for f := range decodeArguments {
		k := b214Heads*f + b214Heads - 1
		delta := centeredPhaseWord(fieldJetResidue(linearPhase[k].Int64()-lowPhase[k].Int64(), b214Q), b214Q)
		note.MaxRelinError = max(note.MaxRelinError, b214Abs(delta))
		decodeArguments[f] += tPlain * delta
	}
	note.CorrectDecodedAfter, note.WrappedAfterRelin, note.MaxDecoderAfterRelin = b214CheckDecode(t, low, lowDec, linear, expected, decodeArguments, linearPhase)
}

func TestBatch214DelayedCoefficientFold(t *testing.T) {
	path := os.Getenv("MOLLU_B214_FIXTURE")
	if path == "" {
		t.Skip("set MOLLU_B214_FIXTURE to the exact B214 fixture")
	}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var fixture b214Fixture
	if err = json.Unmarshal(data, &fixture); err != nil {
		t.Fatal(err)
	}
	if fixture.Schema != "mollu/batch-214/delayed-coefficient-fold/v1" || fixture.N != b214N || fixture.Q != b214Q || fixture.P != b214P || !slices.Equal(fixture.Tokens, []int{259, 421}) || len(fixture.Differences) != b214Features || len(fixture.Means) != b214Features || len(fixture.Cases) != 4 {
		t.Fatal("incompatible B214 fixture")
	}
	valueWords, meanWords := make([]int64, b214N), make([]int64, b214N)
	for f, headDifferences := range fixture.Differences {
		if len(headDifferences) != b214Heads {
			t.Fatal("incompatible F13 feature")
		}
		k := b214Heads*f + b214Heads - 1
		meanWords[k] = fixture.Means[f]
		for h, d := range headDifferences {
			valueWords[k-h] = d
		}
	}
	noise := rlwe.DefaultXe
	var midpointCoordinates int
	var samples []*b214Sample
	if dest := os.Getenv("MOLLU_B214_RECEIPT"); dest != "" {
		file, err := os.OpenFile(dest, os.O_CREATE|os.O_EXCL|os.O_WRONLY, 0o644)
		if err != nil {
			t.Fatal(err)
		}
		exe, err := os.Executable()
		if err != nil {
			t.Fatal(err)
		}
		binaryHash := complexPanelFileHash(t, exe)
		sourceHash := complexPanelFileHash(t, "stories_b214_delayed_coefficient_fold_test.go")
		t.Cleanup(func() {
			status := "pass"
			if t.Failed() {
				status = "failed"
			}
			enc := json.NewEncoder(file)
			enc.SetIndent("", "  ")
			err := enc.Encode(map[string]any{
				"schema": "mollu/batch-214/native-degree-two-fold/v1", "status": status,
				"fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(data)), "binary_sha256": binaryHash, "go_test_source_sha256": sourceHash,
				"source_revision": os.Getenv("MOLLU_B214_SOURCE"),
				"q":               b214Q, "p": b214P, "n": b214N, "gaussian_sigma": noise.Sigma, "gaussian_bound": noise.Bound,
				"secret_weight": b214Weight, "go": runtime.Version(), "goos": runtime.GOOS, "goarch": runtime.GOARCH,
				"gomaxprocs": runtime.GOMAXPROCS(0), "lattigo": "v6.2.0", "samples": samples,
				"centered_midpoint_component_coordinates": midpointCoordinates,
			})
			if err != nil {
				t.Error(err)
			}
			if err = file.Close(); err != nil {
				t.Error(err)
			}
		})
	}
	for i, field := range []uint64{40961, 50177} {
		high, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 9, Q: []uint64{b214Q, b214P}, PlaintextModulus: field, Xs: ring.Ternary{H: b214Weight}, Xe: noise})
		if err != nil {
			t.Fatal(err)
		}
		low, err := bgv.NewParametersFromLiteral(bgv.ParametersLiteral{LogN: 9, Q: []uint64{b214Q}, P: []uint64{b214P}, PlaintextModulus: field, Xs: ring.Ternary{H: b214Weight}, Xe: noise})
		if err != nil {
			t.Fatal(err)
		}
		if i == 0 {
			midpoints := bgv.NewCiphertext(high, 2, 1)
			midpoints.IsBatched = false
			mid := int64((b214P - 1) / 2)
			for d, v := range midpoints.Value {
				base := int64(d+1) * b214P
				packedRaiseCentered(high.RingQ(), []int64{base + mid, base + mid + 1, -base - mid, -base - mid - 1}, v)
			}
			var boundary b214Sample
			b214Lower(t, low, midpoints, &boundary)
			midpointCoordinates = 4 * len(midpoints.Value)
		}
		tInv := new(big.Int).ModInverse(new(big.Int).SetUint64(field), high.RingQ().ModulusAtLevel[1])
		pScaled := new(big.Int).Mul(tInv, big.NewInt(b214P))
		for draw := 0; draw < 3; draw++ {
			skHigh := rlwe.NewKeyGenerator(high).GenSecretKeyNew()
			s, weight := phaseSecret(t, high.RingQ().AtLevel(0), skHigh)
			if weight != b214Weight {
				t.Fatalf("unexpected secret weight %d", weight)
			}
			skLow := packedRaiseKey(low, s)
			if !slices.Equal(skHigh.Value.Q.Coeffs[0], skLow.Value.Q.Coeffs[0]) || !slices.Equal(skHigh.Value.Q.Coeffs[1], skLow.Value.P.Coeffs[0]) {
				t.Fatal("incompatible native value and relin secrets")
			}
			rlk := rlwe.NewKeyGenerator(low).GenRelinearizationKeyNew(skLow)
			highEnc := rlwe.NewEncryptor(high, skHigh)
			highDec, lowDec := rlwe.NewDecryptor(high, skHigh), rlwe.NewDecryptor(low, skLow)
			d := b214Issue(t, high, highEnc, valueWords, tInv)
			valueHash := b214CiphertextHash(t, d)
			noiseD, peakD := b214Noise(t, b214Phase(high, highDec, d), valueWords, tInv, noise)
			for c, name := range []string{"high", "fine"} {
				fixtureCase := fixture.Cases[2*i+c]
				if fixtureCase.Field != field || fixtureCase.Channel != name || len(fixtureCase.Gain) != b214Heads || len(fixtureCase.Numerators) != b214Features {
					t.Fatal("incompatible B214 field/channel record")
				}
				j := make([]int64, b214N)
				copy(j, fixtureCase.Gain)
				g := b214Issue(t, high, highEnc, j, pScaled)
				noiseG, peakG := b214Noise(t, b214Phase(high, highDec, g), j, pScaled, noise)
				var mean *rlwe.Ciphertext
				m, noiseMean := make([]int64, b214N), make([]int64, b214N)
				var peakMean int64
				if name == "high" {
					m = meanWords
					mean = b214Issue(t, high, highEnc, m, pScaled)
					noiseMean, peakMean = b214Noise(t, b214Phase(high, highDec, mean), m, pScaled, noise)
				}
				note := &b214Sample{Field: field, Draw: draw, Channel: name, ValueHash: valueHash, RelinKeyBytes: rlk.BinarySize(), MaxValueError: peakD, MaxGainError: peakG, MaxMeanError: peakMean}
				samples = append(samples, note)
				b214Fold(t, high, low, highDec, lowDec, g, d, mean, j, valueWords, m, noiseG, noiseD, noiseMean, s, fixtureCase.Numerators, rlk, note)
				if b214CiphertextHash(t, d) != valueHash {
					t.Fatal("value ciphertext was modified by the fold")
				}
			}
		}
	}
}
