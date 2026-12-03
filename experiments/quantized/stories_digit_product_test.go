package quantized

import (
	"crypto/sha256"
	"fmt"
	"math"
	"math/big"
	"math/rand/v2"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
	"github.com/tuneinsight/lattigo/v6/ring"
)

const digitProductPlainBits = 59

// The rows carry the body, mask, and optional quadratic component in that
// order. In the NTT representation left operands are Montgomery encoded and
// right operands, products, and output phases are ordinary residues.
type digitProductRows [3][]ring.Poly

type digitProductKernel struct {
	r        *ring.Ring
	baseBits int
	digits   int
	crt      []*big.Int
	modulus  *big.Int
	half     *big.Int
}

func newDigitProductKernel(n, baseBits int) (*digitProductKernel, error) {
	if baseBits != 10 && baseBits != 15 {
		return nil, fmt.Errorf("unsupported digit product base width %d", baseBits)
	}
	generator := ring.NewNTTFriendlyPrimesGenerator(50, 2*uint64(n))
	primes, err := generator.NextAlternatingPrimes(4)
	if err != nil {
		return nil, err
	}
	r, err := ring.NewRing(n, primes)
	if err != nil {
		return nil, err
	}
	k := &digitProductKernel{
		r: r, baseBits: baseBits, digits: (digitProductPlainBits + baseBits - 1) / baseBits,
		modulus: big.NewInt(1), crt: make([]*big.Int, len(primes)),
	}
	for _, prime := range primes {
		k.modulus.Mul(k.modulus, new(big.Int).SetUint64(prime))
	}
	k.half = new(big.Int).Rsh(new(big.Int).Set(k.modulus), 1)
	for i, prime := range primes {
		pi := new(big.Int).SetUint64(prime)
		partial := new(big.Int).Quo(k.modulus, pi)
		inv := new(big.Int).ModInverse(partial, pi)
		if inv == nil {
			return nil, fmt.Errorf("non-coprime NTT moduli")
		}
		k.crt[i] = new(big.Int).Mul(partial, inv)
	}
	return k, nil
}

func (k *digitProductKernel) digitRadix(j int) uint64 {
	if j == k.digits-1 {
		return uint64(1) << (digitProductPlainBits - k.baseBits*j)
	}
	return uint64(1) << k.baseBits
}

func (k *digitProductKernel) validate(planes []tfhe.GLWECiphertext[uint64]) error {
	if len(planes) < 1 || len(planes) > k.digits {
		return fmt.Errorf("wrong active plane count %d", len(planes))
	}
	for _, plane := range planes {
		if len(plane.Value) != 2 || len(plane.Value[0].Coeffs) != k.r.N() || len(plane.Value[1].Coeffs) != k.r.N() {
			return fmt.Errorf("input is outside the rank-one GLWE ring")
		}
	}
	return nil
}

func digitProductSignedResidue(word, q uint64) uint64 {
	if int64(word) >= 0 {
		return word % q
	}
	if magnitude := (-word) % q; magnitude != 0 {
		return q - magnitude
	}
	return 0
}

func (k *digitProductKernel) lift(planes []tfhe.GLWECiphertext[uint64], montgomery bool) digitProductRows {
	var input digitProductRows
	count := min(k.digits, len(planes)+1)
	for component := 0; component < 2; component++ {
		input[component] = make([]ring.Poly, count)
		for j := 0; j < count; j++ {
			out := k.r.NewPoly()
			factor := k.digitRadix(j)
			for qIndex, modulus := range k.r.SubRings {
				q := modulus.Modulus
				for column := 0; column < k.r.N(); column++ {
					var positive, previous uint64
					if j < len(planes) {
						word := planes[j].Value[component].Coeffs[column]
						positive = ring.BRed(digitProductSignedResidue(word, q), factor, q, modulus.BRedConstant)
					}
					if j != 0 {
						previous = digitProductSignedResidue(planes[j-1].Value[component].Coeffs[column], q)
					}
					out.Coeffs[qIndex][column] = ring.CRed(positive+q-previous, q)
				}
			}
			k.r.NTT(out, out)
			if montgomery {
				k.r.MForm(out, out)
			}
			input[component][j] = out
		}
	}
	return input
}

// Evaluate from masked operands and return a degree-two ciphertext without
// invoking a decryptor or depending on an evaluation key.
func (k *digitProductKernel) multiply(left, right []tfhe.GLWECiphertext[uint64]) (digitProductRows, int, error) {
	for _, input := range [][]tfhe.GLWECiphertext[uint64]{left, right} {
		if err := k.validate(input); err != nil {
			return digitProductRows{}, 0, err
		}
	}
	a, b := k.lift(left, true), k.lift(right, false)
	var product digitProductRows
	count := min(k.digits, len(a[0])+len(b[0])-1)
	for c := range product {
		product[c] = make([]ring.Poly, count)
		for i := range product[c] {
			product[c][i] = k.r.NewPoly()
		}
	}
	products := 0
	for i := 0; i < 2; i++ {
		for j := 0; j < 2; j++ {
			for m := range a[i] {
				for n := 0; n < len(b[j]) && m+n < count; n++ {
					k.r.MulCoeffsMontgomeryThenAdd(a[i][m], b[j][n], product[i+j][m+n])
					products++
				}
			}
		}
	}
	return product, products, nil
}

func (k *digitProductKernel) secret(words []uint64) (ring.Poly, error) {
	if len(words) != k.r.N() {
		return ring.Poly{}, fmt.Errorf("wrong secret ring dimension")
	}
	weight := uint64(0)
	for _, word := range words {
		if int64(word) < -1 || int64(word) > 1 {
			return ring.Poly{}, fmt.Errorf("coefficient outside the ternary bound")
		}
		if word != 0 {
			weight++
		}
	}
	bound := new(big.Int).SetUint64((weight + 1) * ((1 << k.baseBits) + 1))
	bound.Lsh(bound, 63)
	bound.Mul(bound, bound)
	bound.Mul(bound, big.NewInt(int64(k.digits*k.r.N())))
	if bound.Cmp(k.half) >= 0 {
		return ring.Poly{}, fmt.Errorf("CRT basis does not uniquely identify the signed product phase")
	}
	out := k.r.NewPoly()
	for i, subring := range k.r.SubRings {
		for j, word := range words {
			out.Coeffs[i][j] = digitProductSignedResidue(word, subring.Modulus)
		}
	}
	k.r.NTT(out, out)
	k.r.MForm(out, out)
	return out, nil
}

func (k *digitProductKernel) centered(p ring.Poly, column int) *big.Int {
	var total, term big.Int
	for i, coefficient := range k.crt {
		term.SetUint64(p.Coeffs[i][column])
		term.Mul(&term, coefficient)
		total.Add(&total, &term)
	}
	total.Mod(&total, k.modulus)
	if total.Cmp(k.half) > 0 {
		total.Sub(&total, k.modulus)
	}
	return &total
}

func (k *digitProductKernel) phase(rows digitProductRows, s ring.Poly, selected bool) [][]*big.Int {
	count := k.r.N()
	if selected {
		count = 1
	}
	phase := make([][]*big.Int, len(rows[0]))
	p := k.r.NewPoly()
	for j := range phase {
		if len(rows[2]) == 0 {
			p.Copy(rows[1][j])
		} else {
			k.r.MulCoeffsMontgomery(rows[2][j], s, p)
			k.r.Add(p, rows[1][j], p)
		}
		k.r.MulCoeffsMontgomery(p, s, p)
		k.r.Add(p, rows[0][j], p)
		k.r.INTT(p, p)
		phase[j] = make([]*big.Int, count)
		for i := range phase[j] {
			phase[j][i] = k.centered(p, i)
		}
	}
	return phase
}

func digitProductRound(numerator *big.Int, denominatorBits int) *big.Int {
	if denominatorBits == 0 {
		return new(big.Int).Set(numerator)
	}
	half := new(big.Int).Lsh(big.NewInt(1), uint(denominatorBits-1))
	return half.Rsh(half.Add(half, numerator), uint(denominatorBits))
}

func (k *digitProductKernel) decode(phase [][]*big.Int, denominatorBits int) int64 {
	var word big.Int
	for i := range phase {
		term := digitProductRound(phase[i][0], denominatorBits)
		word.Add(&word, term.Lsh(term, uint(i*k.baseBits)))
	}
	modulus := big.NewInt(1 << digitProductPlainBits)
	residue := word.Mod(&word, modulus).Int64()
	if residue >= 1<<(digitProductPlainBits-1) {
		residue -= 1 << digitProductPlainBits
	}
	return residue
}

// Independent scalar oracle for either product phase numerators or rounded
// input digits. The selected X^0 coefficient is the negacyclic inner product.
func digitProductAtZero(a, b [][]*big.Int, digits int) [][]*big.Int {
	out := make([][]*big.Int, digits)
	for d := range out {
		out[d] = []*big.Int{new(big.Int)}
	}
	var term big.Int
	for i := range a {
		for j := range b {
			if i+j >= digits {
				break
			}
			x, y := a[i], b[j]
			acc := out[i+j][0]
			acc.Add(acc, term.Mul(x[0], y[0]))
			for c := 1; c < len(x); c++ {
				acc.Sub(acc, term.Mul(x[c], y[len(y)-c]))
			}
		}
	}
	return out
}

// Produce the independently rounded digits and the maximum absolute phase and
// residual over all X coefficients, along with the residual at X^0.
func digitProductAnalyze(phase [][]*big.Int, denominatorBits int) (digits [][]*big.Int, magnitude, residual, selectedResidual float64) {
	digits = make([][]*big.Int, len(phase))
	var frac big.Int
	for j, row := range phase {
		digits[j] = make([]*big.Int, len(row))
		for i, value := range row {
			digit := digitProductRound(value, denominatorBits)
			digits[j][i] = digit
			frac.Sub(value, frac.Lsh(digit, uint(denominatorBits)))
			err := digitProductAbs(&frac, denominatorBits)
			magnitude = max(magnitude, digitProductAbs(value, denominatorBits))
			residual = max(residual, err)
			if i == 0 {
				selectedResidual = max(selectedResidual, err)
			}
		}
	}
	return
}

func digitProductAbs(x *big.Int, shift int) float64 {
	value, _ := x.Float64()
	return math.Ldexp(math.Abs(value), -shift)
}

type digitProductObservation struct {
	BaseBits           int        `json:"base_bits"`
	ActivePlanes       [2]int     `json:"active_planes_left_right"`
	Primes             []uint64   `json:"ntt_primes"`
	NTTProducts        int        `json:"ring_products"`
	OutputPayload      int        `json:"output_coefficient_payload_bytes"`
	WallNS             int64      `json:"product_wall_ns"`
	CPUNS              int64      `json:"product_process_cpu_ns"`
	AllocatedBytes     uint64     `json:"product_allocated_bytes"`
	Left               int64      `json:"decoded_coefficient"`
	Right              int64      `json:"decoded_gap"`
	Target             int64      `json:"required_product"`
	Value              int64      `json:"decoded_product"`
	OperandsExact      bool       `json:"operands_exact"`
	ProductExact       bool       `json:"product_exact"`
	GapOffConstant     int        `json:"gap_off_constant_message_coefficients"`
	LiftMagnitude      [2]float64 `json:"input_max_abs_lifted_phase_left_right"`
	LiftResidual       [2]float64 `json:"input_max_abs_fractional_residual_left_right"`
	SelectedResidual   [2]float64 `json:"input_selected_column_max_abs_fractional_residual_left_right"`
	ProductNoise       float64    `json:"product_selected_column_max_abs_error_from_integer_product"`
	ProductNoiseDigits []string   `json:"product_selected_column_digit_errors_numerators_at_2pow128"`
}

// Ready-input diagnostic for the shared driver. Validation never modifies the
// masked output, and uses independently rounded plaintext digit polynomials
// solely to attribute error. Failed product observations are retained.
func digitMeasureProduct(t *testing.T, baseBits int, coefficient, gap []tfhe.GLWECiphertext[uint64], secret []uint64,
	coefficientWord, gapWord int64,
) digitProductObservation {
	t.Helper()
	k, err := newDigitProductKernel(len(secret), baseBits)
	if err != nil {
		t.Fatal(err)
	}
	s, err := k.secret(secret)
	if err != nil {
		t.Fatal(err)
	}
	if _, _, err := k.multiply(coefficient, gap); err != nil {
		t.Fatal(err)
	}
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startedCPU := mvbCPU(t)
	started := time.Now()
	product, products, err := k.multiply(coefficient, gap)
	wall := time.Since(started).Nanoseconds()
	cpu := mvbCPU(t) - startedCPU
	runtime.ReadMemStats(&after)
	if err != nil {
		t.Fatal(err)
	}
	leftPhase := k.phase(k.lift(coefficient, false), s, false)
	rightPhase := k.phase(k.lift(gap, false), s, false)
	productPhase := k.phase(product, s, true)
	exactPhase := digitProductAtZero(leftPhase, rightPhase, len(productPhase))
	for j := range productPhase {
		if productPhase[j][0].Cmp(exactPhase[j][0]) != 0 {
			t.Fatal("NTT product differs from the exact lifted phase convolution")
		}
	}
	leftDigits, leftBound, leftNoise, selectedLeft := digitProductAnalyze(leftPhase, 64)
	rightDigits, rightBound, rightNoise, selectedRight := digitProductAnalyze(rightPhase, 64)
	roundedProduct := digitProductAtZero(leftDigits, rightDigits, len(productPhase))
	var maxNoise float64
	productNoiseDigits := make([]string, len(productPhase))
	for j := range productPhase {
		noise := new(big.Int).Lsh(roundedProduct[j][0], 128)
		noise.Sub(productPhase[j][0], noise)
		productNoiseDigits[j] = noise.String()
		maxNoise = max(maxNoise, digitProductAbs(noise, 128))
	}
	left, right, answer := k.decode(leftPhase, 64), k.decode(rightPhase, 64), k.decode(productPhase, 128)
	target := coefficientWord * gapWord
	offConstant := 0
	for i := 1; i < k.r.N(); i++ {
		var word uint64
		for j, row := range rightDigits {
			word += uint64(row[i].Int64()) << (j * k.baseBits)
		}
		if word&((1<<digitProductPlainBits)-1) != 0 {
			offConstant++
		}
	}
	return digitProductObservation{
		BaseBits: baseBits, ActivePlanes: [2]int{len(coefficient), len(gap)}, Primes: k.r.ModuliChain(),
		NTTProducts: products, OutputPayload: len(product) * len(product[0]) * len(k.crt) * k.r.N() * 8,
		WallNS: wall, CPUNS: cpu, AllocatedBytes: after.TotalAlloc - before.TotalAlloc,
		Left: left, Right: right, Target: target, Value: answer,
		OperandsExact: left == coefficientWord && right == gapWord && offConstant == 0, ProductExact: answer == target,
		GapOffConstant: offConstant,
		LiftMagnitude:  [2]float64{leftBound, rightBound}, LiftResidual: [2]float64{leftNoise, rightNoise},
		SelectedResidual: [2]float64{selectedLeft, selectedRight}, ProductNoise: maxNoise, ProductNoiseDigits: productNoiseDigits,
	}
}

func TestBatch112DigitProductLookup(t *testing.T) {
	data, err := os.ReadFile("stories_digit_product_test.go")
	if err != nil {
		t.Fatal(err)
	}
	source := fmt.Sprintf("%x", sha256.Sum256(data))
	runDigitLookupCampaign(t, func(t *testing.T, width int, layout string, label string, coefficient, gap int64,
		left, right []tfhe.GLWECiphertext[uint64], secret []uint64,
	) any {
		return struct {
			SourceSHA256 string `json:"product_source_sha256"`
			digitProductObservation
		}{source, digitMeasureProduct(t, width, left, right, secret, coefficient, gap)}
	})
}

func TestBatch112DigitProductQuietFullLeaves(t *testing.T) {
	params := raisedCubicParameters(11, 3)
	issuer := tfhe.NewEncryptor(params)
	secret := issuer.SecretKey.GLWEKey.Value[0].Coeffs
	for _, baseBits := range []int{10, 15} {
		digits := (digitProductPlainBits + baseBits - 1) / baseBits
		encrypt := func(word int64) []tfhe.GLWECiphertext[uint64] {
			out := make([]tfhe.GLWECiphertext[uint64], digits)
			pt := tfhe.NewGLWEPlaintext(params)
			for i := range out {
				width := min((i+1)*baseBits, digitProductPlainBits)
				pt.Value.Coeffs[0] = uint64(word) << (64 - width)
				out[i] = issuer.EncryptGLWEPlaintext(pt)
			}
			return out
		}
		for _, words := range [][2]int64{{-2648, 59}, {2648, -9386}} {
			reading := digitMeasureProduct(t, baseBits, encrypt(words[0]), encrypt(words[1]), secret, words[0], words[1])
			t.Logf("base %d, input %v, output %d, digit error %.3e", baseBits, words, reading.Value, reading.ProductNoise)
			if !reading.OperandsExact || !reading.ProductExact || reading.ProductNoise >= .5 {
				t.Fatalf("quiet full-plane control lost its expected product: %+v", reading)
			}
		}
	}
}

func TestBatch112DigitProductExactKernel(t *testing.T) {
	random := rand.New(rand.NewPCG(112, 0x364b_798a))
	for _, baseBits := range []int{10, 15} {
		k, err := newDigitProductKernel(16, baseBits)
		if err != nil {
			t.Fatal(err)
		}
		fresh := func(digits int) []tfhe.GLWECiphertext[uint64] {
			out := make([]tfhe.GLWECiphertext[uint64], digits)
			for j := range out {
				out[j] = tfhe.NewGLWECiphertextCustom[uint64](1, k.r.N())
				for _, component := range out[j].Value {
					for i := range component.Coeffs {
						component.Coeffs[i] = random.Uint64()
					}
					component.Coeffs[j] = 1 << 63
				}
			}
			return out
		}
		for _, digits := range []int{1, 2, k.digits} {
			a, b := fresh(digits), fresh(k.digits)
			actual, _, err := k.multiply(a, b)
			if err != nil {
				t.Fatal(err)
			}
			// Straight signed lifting and quadratic convolution. Check every
			// component and every ring coordinate before applying a secret.
			numerator := func(input []tfhe.GLWECiphertext[uint64], c, j, i int) *big.Int {
				out := new(big.Int)
				if j < len(input) {
					word := int64(input[j].Value[c].Coeffs[i])
					out.Mul(big.NewInt(word), new(big.Int).SetUint64(k.digitRadix(j)))
				}
				if j > 0 && j-1 < len(input) {
					out.Sub(out, big.NewInt(int64(input[j-1].Value[c].Coeffs[i])))
				}
				return out
			}
			for s, row := range actual {
				for degree, poly := range row {
					k.r.INTT(poly, poly)
					for col := 0; col < k.r.N(); col++ {
						want := new(big.Int)
						for leftS := 0; leftS < 2; leftS++ {
							rightS := s - leftS
							if rightS < 0 || rightS > 1 {
								continue
							}
							for leftB := 0; leftB <= degree; leftB++ {
								for leftX := 0; leftX < k.r.N(); leftX++ {
									x := numerator(a, leftS, leftB, leftX)
									y := numerator(b, rightS, degree-leftB, (col-leftX+k.r.N())%k.r.N())
									x.Mul(x, y)
									if leftX > col {
										x.Neg(x)
									}
									want.Add(want, x)
								}
							}
						}
						if k.centered(poly, col).Cmp(want) != 0 {
							t.Fatalf("base %d, window %d, S^%d B^%d X^%d differs from scalar convolution", baseBits, digits, s, degree, col)
						}
					}
				}
			}
		}
	}
}
