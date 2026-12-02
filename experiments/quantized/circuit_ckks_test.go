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

type signedCKKSPlan struct {
	fixture signedFixture
	poly    bignum.Polynomial
	params  ckks.Parameters
}

func newSignedCKKSPlan(t *testing.T, logScale int) signedCKKSPlan {
	t.Helper()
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
		logQ[i] = logScale
	}
	params, err := ckks.NewParametersFromLiteral(ckks.ParametersLiteral{
		LogN: 13, LogQ: logQ, LogP: []int{34}, LogDefaultScale: logScale,
	})
	checkSignedCKKSError(t, err)
	if params.MaxLevel() != depth || params.LevelsConsumedPerRescaling() != 1 {
		t.Fatal("unexpected CKKS polynomial depth or rescale schedule")
	}
	return signedCKKSPlan{fixture: fixture, poly: poly, params: params}
}

func issueSignedCKKSKeys(p ckks.Parameters, queries int) (sk *rlwe.SecretKey, keys *rlwe.MemEvaluationKeySet, elements []uint64) {
	gen := rlwe.NewKeyGenerator(p)
	sk = gen.GenSecretKeyNew()
	elements = make([]uint64, 4)
	for i := range elements {
		elements[i] = p.GaloisElement((i + 1) * queries)
	}
	galois := gen.GenGaloisKeysNew(elements, sk)
	keys = rlwe.NewMemEvaluationKeySet(gen.GenRelinearizationKeyNew(sk), galois...)
	return
}

type signedCKKSBatch struct {
	plan                 signedCKKSPlan
	queries, slots       int
	divisor              float64
	normalization        rlwe.Scale
	eval                 *ckks.Evaluator
	polyEval             *polynomial.Evaluator
	enc                  *ckks.Encoder
	encryptor            *rlwe.Encryptor
	decryptor            *rlwe.Decryptor
	firstBias, finalBias *rlwe.Plaintext
}

func prepareSignedCKKSBatch(t *testing.T, plan signedCKKSPlan, queries int, sk *rlwe.SecretKey, keys *rlwe.MemEvaluationKeySet) *signedCKKSBatch {
	t.Helper()
	slots := len(plan.fixture.First.Bias) * queries
	if slots <= 0 || slots&(slots-1) != 0 || slots > plan.params.MaxSlots() {
		t.Fatal("fixture does not meet the full-batch packing contract")
	}
	eval := ckks.NewEvaluator(plan.params, keys)
	divisor := float64(plan.fixture.PolynomialInputDivisor)
	runner := &signedCKKSBatch{
		plan: plan, queries: queries, slots: slots, divisor: divisor,
		normalization: rlwe.NewScale(float64(plan.fixture.InputRadius) / divisor),
		eval:          eval, polyEval: polynomial.NewEvaluator(plan.params, eval),
		enc: ckks.NewEncoder(plan.params), encryptor: rlwe.NewEncryptor(plan.params, sk),
		decryptor: rlwe.NewDecryptor(plan.params, sk),
	}
	fillBias := func(bias [8]int, denominator float64) []float64 {
		out := make([]float64, slots)
		for i := range out {
			out[i] = float64(bias[i/queries]) / denominator
		}
		return out
	}
	runner.firstBias = runner.encode(t, fillBias(plan.fixture.First.Bias, divisor), plan.params.MaxLevel())
	runner.finalBias = runner.encode(t, fillBias(plan.fixture.Second.Bias, 1), 0)
	return runner
}

func (r *signedCKKSBatch) encode(t *testing.T, data []float64, level int) *rlwe.Plaintext {
	t.Helper()
	pt := ckks.NewPlaintext(r.plan.params, level)
	pt.LogDimensions = ring.Dimensions{Cols: bits.TrailingZeros(uint(r.slots))}
	pt.Scale = r.plan.params.DefaultScale()
	checkSignedCKKSError(t, r.enc.Encode(data, pt))
	return pt
}

// Repeat the public case sequence when a packed batch exceeds its length.
func (r *signedCKKSBatch) caseIndex(start, slot int) int {
	return (start + slot%r.queries) % len(r.plan.fixture.Cases)
}

func (r *signedCKKSBatch) encodeInputs(t *testing.T, start int) *rlwe.Plaintext {
	t.Helper()
	input := make([]float64, r.slots)
	for i := range input {
		input[i] = float64(r.plan.fixture.Cases[r.caseIndex(start, i)].Input[i/r.queries]) / r.divisor
	}
	return r.encode(t, input, r.plan.params.MaxLevel())
}

func (r *signedCKKSBatch) affine1(t *testing.T, x *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	z := signedCKKSAffine(t, r.eval, x, r.queries, true)
	checkSignedCKKSError(t, r.eval.Add(z, r.firstBias, z))
	return z
}

func (r *signedCKKSBatch) activate(t *testing.T, z *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	// The phase encoded z/divisor. Reinterpret it as z/radius using the
	// exact power-of-two-denominator scale ratio.
	z.Scale = z.Scale.Mul(r.normalization)
	h, err := r.polyEval.Evaluate(z, r.plan.poly, r.plan.params.DefaultScale())
	checkSignedCKKSError(t, err)
	return h
}

func (r *signedCKKSBatch) affine2(t *testing.T, h *rlwe.Ciphertext) *rlwe.Ciphertext {
	t.Helper()
	out := signedCKKSAffine(t, r.eval, h, r.queries, false)
	checkSignedCKKSError(t, r.eval.Add(out, r.finalBias, out))
	return out
}

func (r *signedCKKSBatch) checkOutput(t *testing.T, out *rlwe.Ciphertext, got []complex128, start int) float64 {
	t.Helper()
	if out.Level() != 0 || out.Degree() != 1 || out.Slots() != r.slots || len(got) != r.slots ||
		!out.IsNTT || !out.IsBatched ||
		!(math.Abs(out.Scale.Float64()/r.plan.params.DefaultScale().Float64()-1) <= 1e-10) {
		t.Fatalf("CKKS final metadata mismatch: level=%d degree=%d slots=%d scale=%g",
			out.Level(), out.Degree(), out.Slots(), out.Scale.Float64())
	}
	var maxError float64
	for i, value := range got {
		number, feature := r.caseIndex(start, i), i/r.queries
		want := r.plan.fixture.Cases[number].Output[feature]
		delta := math.Hypot(real(value)-float64(want), imag(value))
		if !(delta <= 0.25) {
			t.Fatalf("CKKS case %d feature %d at slot %d: got %v want %d, complex error %g", number, feature, i, value, want, delta)
		}
		maxError = max(maxError, delta)
	}
	return maxError
}

func signedCKKSWireBytes(t *testing.T, value interface {
	io.WriterTo
	BinarySize() int
}) int64 {
	t.Helper()
	written, err := value.WriteTo(io.Discard)
	checkSignedCKKSError(t, err)
	if written != int64(value.BinarySize()) {
		t.Fatal("CKKS serialization size mismatch")
	}
	return written
}

func TestBatch036SignedCKKS(t *testing.T) {
	plan := newSignedCKKSPlan(t, 31)
	params, fixture := plan.params, plan.fixture
	for _, batch := range []int{1, 8, 16} {
		t.Run(strconv.Itoa(batch)+"_queries", func(t *testing.T) {
			if len(fixture.Cases)%batch != 0 {
				t.Fatal("fixture does not meet the full-batch packing contract")
			}
			sk, keys, elements := issueSignedCKKSKeys(params, batch)
			keySize := signedCKKSWireBytes(t, keys)
			runner := prepareSignedCKKSBatch(t, plan, batch, sk, keys)
			var inputBytes, outputBytes int64
			var maxError, outputLogScale float64
			for start := 0; start < len(fixture.Cases); start += batch {
				x, err := runner.encryptor.EncryptNew(runner.encodeInputs(t, start))
				checkSignedCKKSError(t, err)
				z := runner.affine1(t, x)
				h := runner.activate(t, z)
				out := runner.affine2(t, h)
				got := make([]complex128, runner.slots)
				checkSignedCKKSError(t, runner.enc.Decode(runner.decryptor.DecryptNew(out), got))
				maxError = max(maxError, runner.checkOutput(t, out, got, start))
				nIn, nOut := signedCKKSWireBytes(t, x), signedCKKSWireBytes(t, out)
				if start != 0 && (nIn != inputBytes || nOut != outputBytes) {
					t.Fatal("unexpected CKKS ciphertext wire size")
				}
				inputBytes, outputBytes = nIn, nOut
				outputLogScale = math.Log2(out.Scale.Float64())
			}
			t.Logf("backend=CKKS N=%d Q=%v P=%v Xs=%v Xe=%v",
				params.N(), params.Q(), params.P(), params.Xs(), params.Xe())
			t.Logf("queries=%d cases=%d slots=%d key_bytes=%d input_bytes_per_batch=%d output_bytes_per_batch=%d galois_elements=%v rotation_key_Q_cap=%d input_level=%d output_level=0 input_log2_scale=%d output_log2_scale=%.12f activated_poly_degree=%d affine_rotations=4/3 max_complex_error=%.9g",
				batch, len(fixture.Cases), runner.slots, keySize, inputBytes, outputBytes, elements,
				params.MaxLevel(), params.MaxLevel(), params.LogDefaultScale(), outputLogScale, plan.poly.Degree(), maxError)
		})
	}
}
