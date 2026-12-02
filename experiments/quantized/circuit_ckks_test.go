package quantized

import (
	"io"
	"math"
	"math/big"
	"math/bits"
	"strconv"
	"testing"

	"github.com/tuneinsight/lattigo/v6/circuits/ckks/polynomial"
	"github.com/tuneinsight/lattigo/v6/core/rlwe"
	"github.com/tuneinsight/lattigo/v6/ring"
	"github.com/tuneinsight/lattigo/v6/schemes/ckks"
	"github.com/tuneinsight/lattigo/v6/utils/bignum"
)

func checkSignedCKKSError(t *testing.T, err error) {
	t.Helper()
	if err != nil {
		t.Fatal(err)
	}
}

// Convert P((radius/divisor)*y) exactly before rounding its Chebyshev
// coefficients to the precision used for the encrypted evaluation.
func signedCKKSPolynomial(t *testing.T, fixture signedFixture) bignum.Polynomial {
	t.Helper()
	coeffs := make([]big.Rat, len(fixture.Polynomial))
	power := []big.Rat{*big.NewRat(1, 1)}
	ratio := big.NewRat(int64(fixture.InputRadius), int64(fixture.PolynomialInputDivisor))
	ratioPower := big.NewRat(1, 1)
	half := big.NewRat(1, 2)
	for degree, encoded := range fixture.Polynomial {
		coefficient, ok := new(big.Rat).SetString(encoded)
		if !ok || degree%2 == 0 && coefficient.Sign() != 0 {
			t.Fatalf("invalid odd polynomial coefficient of degree %d", degree)
		}
		coefficient.Mul(coefficient, ratioPower)
		var term big.Rat
		for j := range power {
			coeffs[j].Add(&coeffs[j], term.Mul(coefficient, &power[j]))
		}
		if degree+1 < len(fixture.Polynomial) {
			// y T_0 = T_1 and y T_j = (T_{j-1} + T_{j+1})/2.
			next := make([]big.Rat, len(power)+1)
			next[1].Set(&power[0])
			for j := 1; j < len(power); j++ {
				term.Mul(&power[j], half)
				next[j-1].Add(&next[j-1], &term)
				next[j+1].Add(&next[j+1], &term)
			}
			power = next
			ratioPower.Mul(ratioPower, ratio)
		}
	}
	floats := make([]*big.Float, len(coeffs))
	for i := range coeffs {
		floats[i] = new(big.Float).SetPrec(128).SetRat(&coeffs[i])
	}
	poly := bignum.NewPolynomial(bignum.Chebyshev, floats, [2]float64{-1, 1})
	poly.IsEven = false
	return poly
}

// With R the one-feature rotation, split opposite feature pairs into
// S=(I+R^4)x and D=(I-R^4)x. The first kernel is
// D+RD-R^2D+R^3S. The second is (I+R^2)S+R(R^2-I)S.
func signedCKKSAffine(t *testing.T, eval *ckks.Evaluator, x *rlwe.Ciphertext, batch int, first bool) *rlwe.Ciphertext {
	t.Helper()
	opposite, err := eval.RotateNew(x, 4*batch)
	checkSignedCKKSError(t, err)
	sum, err := eval.AddNew(x, opposite)
	checkSignedCKKSError(t, err)
	if first {
		diff, err := eval.SubNew(x, opposite)
		checkSignedCKKSError(t, err)
		shifts, err := eval.RotateHoistedNew(diff, []int{batch, 2 * batch})
		checkSignedCKKSError(t, err)
		last, err := eval.RotateNew(sum, 3*batch)
		checkSignedCKKSError(t, err)
		checkSignedCKKSError(t, eval.Add(diff, shifts[batch], diff))
		checkSignedCKKSError(t, eval.Sub(diff, shifts[2*batch], diff))
		checkSignedCKKSError(t, eval.Add(diff, last, diff))
		return diff
	}
	shift, err := eval.RotateNew(sum, 2*batch)
	checkSignedCKKSError(t, err)
	diff, err := eval.SubNew(shift, sum)
	checkSignedCKKSError(t, err)
	last, err := eval.RotateNew(diff, batch)
	checkSignedCKKSError(t, err)
	checkSignedCKKSError(t, eval.Add(sum, shift, sum))
	checkSignedCKKSError(t, eval.Add(sum, last, sum))
	return sum
}

func TestBatch036SignedCKKS(t *testing.T) {
	fixture := loadFixture(t)
	if fixture.First.Kernel != [8]int{1, 1, -1, 1, -1, -1, 1, 1} ||
		fixture.Second.Kernel != [8]int{1, -1, 1, 1, 1, -1, 1, 1} {
		t.Fatal("fixture kernel does not match the opposite-pair schedule")
	}
	poly := signedCKKSPolynomial(t, fixture)
	depth := poly.Depth()
	logQ := make([]int, depth+1)
	logQ[0] = 36
	for i := 1; i < len(logQ); i++ {
		logQ[i] = 31
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: logQ, LogP: []int{34}, LogDefaultScale: 31,
	})
	checkSignedCKKSError(t, err)
	if params.MaxLevel() != depth || params.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("unexpected CKKS polynomial depth or rescale schedule")
	}
	width := len(fixture.First.Bias)
	divisor := float64(fixture.PolynomialInputDivisor)
	scaleRatio := float64(fixture.InputRadius) / divisor
	for _, batch := range []int{1, 8, 16} {
		t.Run(strconv.Itoa(batch)+"_queries", func(t *testing.T) {
			slots := width * batch
			if len(fixture.Cases)%batch != 0 || slots > params.MaxSlots() {
				t.Fatal("fixture does not meet the full-batch packing contract")
			}
			gen := rlwe.NewKeyGenerator(params)
			sk := gen.GenSecretKeyNew()
			elements := make([]uint64, 4)
			for i := range elements {
				elements[i] = params.GaloisElement((i + 1) * batch)
			}
			galois := gen.GenGaloisKeysNew(elements, sk)
			keys := rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), galois...)
			keySize, err := keys.WriteTo(io.Discard)
			checkSignedCKKSError(t, err)
			if keySize != int64(keys.BinarySize()) {
				t.Fatal("CKKS key serialization size mismatch")
			}
			eval := ckks.NewEvaluator(params, keys)
			polyEval := polynomial.NewEvaluator(params, eval)
			enc := ckks.NewEncoder(params)
			encryptor, decryptor := rlwe.NewEncryptor(params, sk), rlwe.NewDecryptor(params, sk)
			encode := func(data []float64, level int, scale rlwe.Scale) *rlwe.Plaintext {
				pt := ckks.NewPlaintext(params, level)
				pt.LogDimensions = ring.Dimensions{Cols: bits.TrailingZeros(uint(slots))}
				pt.Scale = scale
				checkSignedCKKSError(t, enc.Encode(data, pt))
				return pt
			}
			fillBias := func(bias [8]int, denominator float64) []float64 {
				out := make([]float64, slots)
				for i := range out {
					out[i] = float64(bias[i/batch]) / denominator
				}
				return out
			}
			bias1 := encode(fillBias(fixture.First.Bias, divisor), params.MaxLevel(), params.DefaultScale())
			bias2 := encode(fillBias(fixture.Second.Bias, 1), 0, params.DefaultScale())
			var inputBytes, outputBytes int64
			var maxError, outputLogScale float64
			for start := 0; start < len(fixture.Cases); start += batch {
				input := make([]float64, slots)
				for i := range input {
					input[i] = float64(fixture.Cases[start+i%batch].Input[i/batch]) / divisor
				}
				x, err := encryptor.EncryptNew(encode(input, params.MaxLevel(), params.DefaultScale()))
				checkSignedCKKSError(t, err)
				nIn, err := x.WriteTo(io.Discard)
				checkSignedCKKSError(t, err)
				z := signedCKKSAffine(t, eval, x, batch, true)
				checkSignedCKKSError(t, eval.Add(z, bias1, z))
				// The phase encoded z/divisor. Reinterpret it as z/radius
				// using the exact power-of-two-denominator scale ratio.
				z.Scale = z.Scale.Mul(rlwe.NewScale(scaleRatio))
				h, err := polyEval.Evaluate(z, poly, params.DefaultScale())
				checkSignedCKKSError(t, err)
				out := signedCKKSAffine(t, eval, h, batch, false)
				checkSignedCKKSError(t, eval.Add(out, bias2, out))
				if out.Level() != 0 || out.Degree() != 1 || out.Slots() != slots ||
					!out.IsNTT || !out.IsBatched ||
					!(math.Abs(out.Scale.Float64()/params.DefaultScale().Float64()-1) <= 1e-10) {
					t.Fatalf("CKKS final metadata mismatch: level=%d degree=%d slots=%d scale=%g",
						out.Level(), out.Degree(), out.Slots(), out.Scale.Float64())
				}
				got := make([]complex128, slots)
				checkSignedCKKSError(t, enc.Decode(decryptor.DecryptNew(out), got))
				for i, value := range got {
					record, feature := start+i%batch, i/batch
					want := fixture.Cases[record].Output[feature]
					delta := math.Hypot(real(value)-float64(want), imag(value))
					if !(delta <= 0.25) {
						t.Fatalf("CKKS case %d feature %d: got %v want %d, complex error %g", record, feature, value, want, delta)
					}
					maxError = max(maxError, delta)
				}
				nOut, err := out.WriteTo(io.Discard)
				checkSignedCKKSError(t, err)
				if (nIn != int64(x.BinarySize()) || nOut != int64(out.BinarySize())) ||
					(start != 0 && (nIn != inputBytes || nOut != outputBytes)) {
					t.Fatal("unexpected CKKS ciphertext wire size")
				}
				inputBytes, outputBytes = nIn, nOut
				outputLogScale = math.Log2(out.Scale.Float64())
			}
			t.Logf("backend=CKKS N=%d Q=%v P=%v Xs=%v Xe=%v",
				params.N(), params.Q(), params.P(), params.Xs(), params.Xe())
			t.Logf("queries=%d cases=%d slots=%d key_bytes=%d input_bytes_per_batch=%d output_bytes_per_batch=%d galois_elements=%v rotation_key_Q_cap=%d input_level=%d output_level=0 input_log2_scale=%d output_log2_scale=%.12f activated_poly_degree=%d affine_rotations=4/3 max_complex_error=%.9g",
				batch, len(fixture.Cases), slots, keySize, inputBytes, outputBytes, elements,
				params.MaxLevel(), params.MaxLevel(), params.LogDefaultScale(), outputLogScale, poly.Degree(), maxError)
		})
	}
}
