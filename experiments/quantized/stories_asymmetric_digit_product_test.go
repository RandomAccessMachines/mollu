package quantized

import (
	"crypto/sha256"
	"fmt"
	"math/big"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

func digitExternalGapDigits(gap int64, baseBits int) [2]int64 {
	base := int64(1) << baseBits
	high := (gap + base/2) >> baseBits
	return [2]int64{gap - base*high, high}
}

// Multiply a torus-coordinate GLWE vector by two encrypted balanced gap
// digits. The high digit is applied through the public carry-lattice shift.
// This output remains rank one and eligible for the same coordinate decoder.
func digitExternalProduct(eval *tfhe.Evaluator[uint64], baseBits int, coefficient []tfhe.GLWECiphertext[uint64],
	digits [2]tfhe.FFTGGSWCiphertext[uint64],
) []tfhe.GLWECiphertext[uint64] {
	depth := digitLookupDepth(baseBits)
	out := make([]tfhe.GLWECiphertext[uint64], min(depth, len(coefficient)+1))
	for j := range out {
		out[j] = tfhe.NewGLWECiphertext(eval.Params)
		if j < len(coefficient) {
			eval.ExternalProdGLWETo(out[j], digits[0], coefficient[j])
		}
	}
	for j := 1; j < len(out); j++ {
		if j == depth-1 {
			top := eval.ExternalProdGLWE(digits[1], coefficient[j-1])
			factor := uint64(1) << (baseBits - digitLookupDiagonalBits(baseBits, j))
			eval.ScalarMulAddGLWETo(out[j], top, factor)
		} else {
			eval.ExternalProdAddGLWETo(out[j], digits[1], coefficient[j-1])
		}
	}
	return out
}

func digitExternalDecode(phases [][]uint64, size, baseBits int) []int64 {
	depth := digitLookupDepth(baseBits)
	roundHalf := new(big.Int).Lsh(big.NewInt(1), 63)
	result := make([]int64, size)
	var previous, numerator big.Int
	for i := range result {
		previous.SetInt64(0)
		var word uint64
		for j := 0; j < min(depth, len(phases)+1); j++ {
			var value int64
			if j < len(phases) {
				value = int64(phases[j][i])
			}
			numerator.SetInt64(value)
			numerator.Lsh(&numerator, uint(digitLookupDiagonalBits(baseBits, j)))
			numerator.Sub(&numerator, &previous)
			word += uint64(digitLookupRounded(&numerator, roundHalf)) << (j * baseBits)
			previous.SetInt64(value)
		}
		result[i] = int64(word<<(64-digitLookupModulusBits)) >> (64 - digitLookupModulusBits)
	}
	return result
}

type digitExternalObservation struct {
	BaseBits              int               `json:"base_bits"`
	ActivePlanes          int               `json:"active_lookup_planes"`
	OutputPlanes          int               `json:"output_planes"`
	ExternalProducts      int               `json:"external_products"`
	PreparedGapBytes      int               `json:"prepared_gap_serialized_bytes"`
	PreparedGapSHA256     string            `json:"prepared_gap_sha256"`
	IssueWallNS           int64             `json:"prepared_gap_issue_wall_ns"`
	IssueCPU              int64             `json:"prepared_gap_issue_process_cpu_ns"`
	OnlineWallNS          int64             `json:"product_wall_ns"`
	OnlineCPU             int64             `json:"product_process_cpu_ns"`
	OnlineAllocated       uint64            `json:"product_allocated_bytes"`
	OutputPayload         int               `json:"output_coefficient_payload_bytes"`
	GapWord               int64             `json:"gap_word"`
	GapDigits             [2]int64          `json:"gap_digits"`
	Target                int64             `json:"required_product"`
	Input                 int64             `json:"decoded_input"`
	Value                 int64             `json:"decoded_product"`
	ProductExact          bool              `json:"product_exact"`
	DecodedWordMismatches int               `json:"ring_coefficient_mismatches_against_decoded_input"`
	ActiveEquationErrors  []int64           `json:"torus_coordinate_equation_selected_errors"`
	PeakEquationError     []uint64          `json:"torus_coordinate_equation_all_ring_peak_errors"`
	InputLift             digitLookupPrefix `json:"input_lift_residual"`
	ProductLift           digitLookupPrefix `json:"output_lift_residual"`
}

type digitExternalPrepared struct {
	gadget    [2]tfhe.FFTGGSWCiphertext[uint64]
	digits    [2]int64
	wall, cpu int64
	bytes     int
	digest    string
}

func digitPrepareExternal(t *testing.T, baseBits int, secret []uint64, gapWord int64) digitExternalPrepared {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	if len(secret) != params.PolyRank() {
		t.Fatal("wrong digit external-product secret shape")
	}
	key := tfhe.NewSecretKey(params)
	copy(key.LWELargeKey.Value, secret)
	issuer := tfhe.NewEncryptorWithKey(params, key)
	issuer.FwdFFTGLWESecretKeyTo(issuer.SecretKey.FFTGLWEKey, issuer.SecretKey.GLWEKey)
	prepared := digitExternalPrepared{digits: digitExternalGapDigits(gapWord, baseBits)}
	pt := tfhe.NewGLWEPlaintext(params)
	startedCPU := mvbCPU(t)
	started := time.Now()
	for j, digit := range prepared.digits {
		pt.Value.Coeffs[0] = uint64(digit)
		prepared.gadget[j] = issuer.EncryptFFTGGSWPoly(pt.Value, params.BlindRotateParams())
	}
	prepared.wall, prepared.cpu = time.Since(started).Nanoseconds(), mvbCPU(t)-startedCPU
	hash := sha256.New()
	for _, row := range prepared.gadget {
		n, err := row.WriteTo(hash)
		if err != nil || int(n) != row.ByteSize() {
			t.Fatalf("prepared digit serialization: %d, %v", n, err)
		}
		prepared.bytes += int(n)
	}
	prepared.digest = fmt.Sprintf("%x", hash.Sum(nil))
	return prepared
}

func digitMeasureExternal(t *testing.T, baseBits int, coefficient []tfhe.GLWECiphertext[uint64], secret []uint64,
	coefficientWord, gapWord int64, prepared digitExternalPrepared,
) digitExternalObservation {
	t.Helper()
	params := raisedCubicParameters(11, 3)
	if len(secret) != params.PolyRank() || len(coefficient) < 1 || len(coefficient) > digitLookupDepth(baseBits) {
		t.Fatal("wrong digit external-product input shape")
	}
	eval := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{})
	_ = digitExternalProduct(eval, baseBits, coefficient, prepared.gadget)
	var before, after runtime.MemStats
	runtime.ReadMemStats(&before)
	startedCPU := mvbCPU(t)
	started := time.Now()
	output := digitExternalProduct(eval, baseBits, coefficient, prepared.gadget)
	productWall, productCPU := time.Since(started).Nanoseconds(), mvbCPU(t)-startedCPU
	runtime.ReadMemStats(&after)

	depth := digitLookupDepth(baseBits)
	inputPhases, outputPhases := make([][]uint64, depth), make([][]uint64, depth)
	for j, input := range coefficient {
		inputPhases[j] = digitLookupBinaryPhase(input, secret)
	}
	for j, out := range output {
		outputPhases[j] = digitLookupBinaryPhase(out, secret)
	}
	decodedInput := digitExternalDecode(inputPhases[:len(coefficient)], len(secret), baseBits)
	decodedOutput := digitExternalDecode(outputPhases[:len(output)], len(secret), baseBits)
	var mismatches int
	const mask = (1 << digitLookupModulusBits) - 1
	expected := make([]int64, len(secret))
	for i, word := range decodedInput {
		expected[i] = int64((uint64(word)*uint64(gapWord))<<(64-digitLookupModulusBits)) >> (64 - digitLookupModulusBits)
		if uint64(expected[i])&mask != uint64(decodedOutput[i])&mask {
			mismatches++
		}
	}
	inputWords := append([]int64(nil), decodedInput...)
	inputWords[0], expected[0] = coefficientWord, coefficientWord*gapWord

	selectedEquation, peakEquation := make([]int64, len(output)), make([]uint64, len(output))
	for j := range output {
		factor := uint64(1)
		if j == depth-1 {
			factor <<= baseBits - digitLookupDiagonalBits(baseBits, j)
		}
		for i, value := range outputPhases[j] {
			var phase uint64
			if j < len(coefficient) {
				phase = uint64(prepared.digits[0]) * inputPhases[j][i]
			}
			if j > 0 {
				phase += factor * uint64(prepared.digits[1]) * inputPhases[j-1][i]
			}
			err := int64(value - phase)
			if i == 0 {
				selectedEquation[j] = err
			}
			peakEquation[j] = max(peakEquation[j], digitLookupAbsoluteWord(err))
		}
	}

	return digitExternalObservation{
		BaseBits: baseBits, ActivePlanes: len(coefficient), OutputPlanes: len(output),
		ExternalProducts: len(coefficient) + len(output) - 1, PreparedGapBytes: prepared.bytes,
		PreparedGapSHA256: prepared.digest,
		IssueWallNS:       prepared.wall, IssueCPU: prepared.cpu, OnlineWallNS: productWall, OnlineCPU: productCPU,
		OnlineAllocated: after.TotalAlloc - before.TotalAlloc, OutputPayload: len(output) * 2 * len(secret) * 8,
		GapWord: gapWord, GapDigits: prepared.digits, Target: expected[0], Input: decodedInput[0], Value: decodedOutput[0],
		ProductExact: decodedOutput[0] == expected[0], DecodedWordMismatches: mismatches,
		ActiveEquationErrors: selectedEquation, PeakEquationError: peakEquation,
		InputLift:   digitLookupReadPrefix(inputPhases, inputWords, baseBits, len(coefficient), 1),
		ProductLift: digitLookupReadPrefix(outputPhases, expected, baseBits, len(output), 1),
	}
}

func TestBatch114BalancedGapDigits(t *testing.T) {
	for _, bits := range []int{10, 15} {
		base := int64(1) << bits
		for gap := int64(-9386); gap <= 9386; gap++ {
			d := digitExternalGapDigits(gap, bits)
			if d[0]+base*d[1] != gap || d[0] < -base/2 || d[0] >= base/2 {
				t.Fatalf("invalid balanced gap decomposition at base %d, gap %d", base, gap)
			}
		}
	}
}

func TestBatch114DigitExternalLookup(t *testing.T) {
	data, err := os.ReadFile("stories_asymmetric_digit_product_test.go")
	if err != nil {
		t.Fatal(err)
	}
	source := fmt.Sprintf("%x", sha256.Sum256(data))
	type preparedIdentity struct {
		key      *uint64
		baseBits int
		label    string
	}
	issued := make(map[preparedIdentity]digitExternalPrepared)
	runDigitLookupCampaign(t, func(t *testing.T, width int, layout string, label string, coefficient, gap int64,
		left, right []tfhe.GLWECiphertext[uint64], secret []uint64,
	) any {
		if len(left) != len(right) {
			// B112's asymmetric GLWE width control repeats the left prefix.
			return map[string]string{"status": "already_measured_for_this_left_prefix"}
		}
		id := preparedIdentity{&secret[0], width, label}
		prepared, found := issued[id]
		if !found {
			prepared = digitPrepareExternal(t, width, secret, gap)
			issued[id] = prepared
		}
		return struct {
			SourceSHA256 string `json:"asymmetric_product_source_sha256"`
			digitExternalObservation
		}{source, digitMeasureExternal(t, width, left, secret, coefficient, gap, prepared)}
	})
}
