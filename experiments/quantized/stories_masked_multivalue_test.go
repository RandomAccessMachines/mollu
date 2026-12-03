package quantized

import (
	"crypto/sha256"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"math"
	"os"
	"runtime"
	"syscall"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/math/poly"
	"github.com/sp301415/tfhe-go/tfhe"
)

const (
	mvbDegree    = 8192
	mvbCellWidth = 16
	mvbStep      = uint64(1 << 47)
)

type mvbFixture struct {
	Schema string     `json:"schema"`
	Table  [][2]int64 `json:"table"`
	Origin int        `json:"signed_origin"`
	Probes []mvbProbe `json:"probes"`
}

type mvbProbe struct {
	Label   string `json:"label"`
	GapWord int64  `json:"gap_word"`
	Direct  bool   `json:"direct_control"`
}

type mvbInput struct {
	Ciphertext tfhe.LWECiphertext[uint64]
	Hash       string
	Noise      int64
}

type mvbObservation struct {
	Label                  string    `json:"label"`
	InputSHA256            string    `json:"input_sha256"`
	InputNoise             int64     `json:"input_noise"`
	MaskedCoefficientCount int       `json:"masked_coefficient_count"`
	PhaseAddress           int       `json:"phase_address"`
	IntegerAddress         int       `json:"integer_address"`
	NativeAddress          int       `json:"native_address"`
	NativeRoundingDiffs    int       `json:"native_rounding_differences"`
	Words                  [2]int64  `json:"table_words"`
	ResidualMax            uint64    `json:"accumulator_max_residual"`
	ResidualRMS            float64   `json:"accumulator_rms_residual"`
	ConvolvedResidual      [2]int64  `json:"convolved_residual"`
	NativeResidual         [2]int64  `json:"native_residual"`
	DirectResidual         *[2]int64 `json:"two_rotation_residual,omitempty"`
	RotationWallNS         int64     `json:"rotation_wall_ns"`
	ExtractionWallNS       int64     `json:"extraction_wall_ns"`
	TwoRotationWallNS      int64     `json:"two_rotation_wall_ns,omitempty"`
	SharedCPUNS            int64     `json:"shared_process_cpu_ns"`
	SharedAllocatedBytes   uint64    `json:"shared_allocated_bytes"`
}

type mvbArm struct {
	Draw         int              `json:"draw"`
	BaseBits     int              `json:"base_bits"`
	Digits       int              `json:"digits"`
	RawKeyBytes  int64            `json:"raw_key_bytes"`
	KeyBytes     int64            `json:"serialized_key_bytes"`
	KeySHA256    string           `json:"key_sha256"`
	KeyGenWallNS int64            `json:"keygen_wall_ns"`
	Observations []mvbObservation `json:"observations"`
}

func mvbModSwitch(word uint64) int {
	return int(((word >> 50) + ((word >> 49) & 1)) & (2*mvbDegree - 1))
}

func mvbSigned(address int) int {
	return (address+mvbDegree)&(2*mvbDegree-1) - mvbDegree
}

func mvbDotPhase(sample tfhe.LWECiphertext[uint64], secret []uint64) uint64 {
	if len(sample.Value) != len(secret)+1 {
		panic("LWE secret dimension does not match the sample")
	}
	phase := sample.Value[0]
	for i, coefficient := range secret {
		phase += sample.Value[i+1] * coefficient
	}
	return phase
}

func mvbDigest(words []uint64) string {
	digest := sha256.New()
	var word [8]byte
	for _, value := range words {
		binary.LittleEndian.PutUint64(word[:], value)
		_, _ = digest.Write(word[:])
	}
	return fmt.Sprintf("%x", digest.Sum(nil))
}

func mvbConvolutionConstant(coefficients, multiplier []uint64) uint64 {
	result := coefficients[0] * multiplier[0]
	for i, value := range multiplier[1:] {
		result -= coefficients[len(coefficients)-1-i] * value
	}
	return result
}

func mvbTable(t *testing.T, f mvbFixture) (folded [2][]uint64, differences [2]poly.Poly[uint64]) {
	t.Helper()
	assignments := make(map[int][2]uint64)
	for i, row := range f.Table {
		address := (f.Origin + i) * mvbCellWidth & (2*mvbDegree - 1)
		cell := (address & (mvbDegree - 1)) / mvbCellWidth
		words := [2]uint64{uint64(row[0]), uint64(row[1])}
		if address >= mvbDegree {
			words[0], words[1] = -words[0], -words[1]
		}
		if previous, ok := assignments[cell]; ok && previous != words {
			t.Fatal("negacyclic table collision")
		}
		assignments[cell] = words
	}
	if len(assignments) != mvbDegree/mvbCellWidth {
		t.Fatal("incomplete negacyclic table")
	}
	for j := range folded {
		folded[j] = make([]uint64, mvbDegree)
		for i := range folded[j] {
			folded[j][i] = assignments[i/mvbCellWidth][j]
		}
		differences[j] = poly.NewPoly[uint64](mvbDegree)
		differences[j].Coeffs[0] = folded[j][0] + folded[j][mvbDegree-1]
		for i := 1; i < mvbDegree; i++ {
			differences[j].Coeffs[i] = folded[j][i] - folded[j][i-1]
		}
	}
	return
}

func mvbCPU(t *testing.T) int64 {
	t.Helper()
	var usage syscall.Rusage
	if err := syscall.Getrusage(syscall.RUSAGE_SELF, &usage); err != nil {
		t.Fatal(err)
	}
	return usage.Utime.Nano() + usage.Stime.Nano()
}

func mvbNativeAddress(eval *tfhe.Evaluator[uint64], ct tfhe.LWECiphertext[uint64], secret []uint64) (native, exact, differences int) {
	for i, word := range ct.Value {
		actual, ideal := eval.ModSwitch(word), mvbModSwitch(word)
		if actual != ideal {
			differences++
		}
		if i == 0 || secret[i-1] == 1 {
			native += actual
			exact += ideal
		}
	}
	return mvbSigned(native), mvbSigned(exact), differences
}

func mvbMeasure(t *testing.T, draw, baseBits, digits int, sharedKey tfhe.SecretKey[uint64], f mvbFixture, inputs []mvbInput) mvbArm {
	t.Helper()
	literal := mvbParameters()
	literal.BlindRotateParams.Base, literal.BlindRotateParams.Level = 1<<baseBits, digits
	params := literal.Compile()
	enc := tfhe.NewEncryptorWithKey(params, sharedKey)
	start := time.Now()
	bank := enc.GenBlindRotateKeyParallel()
	keygenTime := time.Since(start)
	keyHash := sha256.New()
	bytes, err := bank.WriteTo(keyHash)
	if err != nil || bytes != int64(bank.ByteSize()) {
		t.Fatalf("key stream length %d, expected %d, error %v", bytes, bank.ByteSize(), err)
	}
	arm := mvbArm{Draw: draw, BaseBits: baseBits, Digits: digits,
		RawKeyBytes: int64(params.LWEDimension() * digits * mvbDegree * 4 * 8),
		KeyBytes:    bytes, KeySHA256: fmt.Sprintf("%x", keyHash.Sum(nil)), KeyGenWallNS: keygenTime.Nanoseconds()}
	eval := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	folded, differences := mvbTable(t, f)
	shared, direct := tfhe.NewLUT(params), [2]tfhe.LookUpTable[uint64]{tfhe.NewLUT(params), tfhe.NewLUT(params)}
	for i := 0; i < mvbDegree; i++ {
		shared.Value[0].Coeffs[i] = mvbStep / 2
		for output := range direct {
			direct[output].Value[0].Coeffs[i] = folded[output][i] * mvbStep
		}
	}
	accumulator := tfhe.NewGLWECiphertext(params)
	product := tfhe.NewGLWECiphertext(params)
	samples := [2]tfhe.LWECiphertext[uint64]{
		tfhe.NewLWECiphertextCustom[uint64](mvbDegree), tfhe.NewLWECiphertextCustom[uint64](mvbDegree),
	}
	phase := tfhe.NewGLWEPlaintext(params)
	residual := make([]uint64, mvbDegree)
	// Warm the same shared blind rotation and both extraction paths used below.
	eval.BlindRotateTo(accumulator, inputs[0].Ciphertext, shared)
	for j := range differences {
		for k := range product.Value {
			eval.PolyEvaluator.MulPolyTo(product.Value[k], accumulator.Value[k], differences[j])
		}
		product.AsLWECiphertextTo(0, samples[j])
	}
	for i, input := range inputs {
		probe := f.Probes[i]
		ct := input.Ciphertext
		native, integer, count := mvbNativeAddress(eval, ct, sharedKey.LWEKey.Value)
		observation := mvbObservation{Label: probe.Label, InputSHA256: input.Hash, InputNoise: input.Noise,
			NativeAddress: native, IntegerAddress: integer, NativeRoundingDiffs: count,
			PhaseAddress: mvbSigned(mvbModSwitch(mvbDotPhase(ct, sharedKey.LWEKey.Value)))}
		for _, word := range ct.Value[1:] {
			if word != 0 {
				observation.MaskedCoefficientCount++
			}
		}
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		startCPU := mvbCPU(t)
		start = time.Now()
		eval.BlindRotateTo(accumulator, ct, shared)
		middle := time.Now()
		for j := range differences {
			for k := range product.Value {
				eval.PolyEvaluator.MulPolyTo(product.Value[k], accumulator.Value[k], differences[j])
			}
			product.AsLWECiphertextTo(0, samples[j])
		}
		end := time.Now()
		observation.SharedCPUNS = mvbCPU(t) - startCPU
		runtime.ReadMemStats(&after)
		observation.SharedAllocatedBytes = after.TotalAlloc - before.TotalAlloc
		observation.RotationWallNS = middle.Sub(start).Nanoseconds()
		observation.ExtractionWallNS = end.Sub(middle).Nanoseconds()
		enc.DecryptGLWEPhaseTo(phase, accumulator)
		var square float64
		for j, coefficient := range phase.Value.Coeffs {
			reference := mvbStep / 2
			if (j+native)&mvbDegree != 0 {
				reference = -reference
			}
			residual[j] = coefficient - reference
			magnitude := residual[j]
			if int64(magnitude) < 0 {
				magnitude = -magnitude
			}
			observation.ResidualMax = max(observation.ResidualMax, magnitude)
			square += float64(magnitude) * float64(magnitude)
		}
		observation.ResidualRMS = math.Sqrt(square / mvbDegree)
		for j := range differences {
			word := folded[j][native&(mvbDegree-1)]
			if native < 0 {
				word = -word
			}
			observation.Words[j] = int64(word)
			observation.ConvolvedResidual[j] = int64(mvbConvolutionConstant(residual, differences[j].Coeffs))
			extracted := mvbDotPhase(samples[j], sharedKey.LWELargeKey.Value)
			observation.NativeResidual[j] = int64(extracted - word*mvbStep)
			if observation.ConvolvedResidual[j] != observation.NativeResidual[j] {
				t.Fatalf("%s word %d convolved and extracted phases differ: %+v", probe.Label, j, observation)
			}
		}
		if probe.Direct {
			check := [2]int64{}
			start = time.Now()
			for j, lut := range direct {
				eval.BlindRotateTo(accumulator, ct, lut)
				accumulator.AsLWECiphertextTo(0, samples[j])
			}
			observation.TwoRotationWallNS = time.Since(start).Nanoseconds()
			for j, sample := range samples {
				check[j] = int64(mvbDotPhase(sample, sharedKey.LWELargeKey.Value) - uint64(observation.Words[j])*mvbStep)
			}
			observation.DirectResidual = &check
		}
		arm.Observations = append(arm.Observations, observation)
	}
	return arm
}

func mvbParameters() tfhe.ParametersLiteral[uint64] {
	parameters := tfhe.ParamsUint4
	parameters.PolyRank, parameters.LUTSize = mvbDegree, mvbDegree
	parameters.BootstrapOrder = tfhe.OrderBlindRotateKeySwitch
	return parameters
}

func TestBatch094MaskedMultiValue(t *testing.T) {
	fixture, output := os.Getenv("MOLLU_B094_FIXTURE"), os.Getenv("MOLLU_B094_RECEIPT")
	if fixture == "" || output == "" {
		t.Skip("requires a pinned Batch 094 public fixture and a fresh receipt destination")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" {
		t.Fatal("Batch 094 expects GOMAXPROCS=2 and GOGC=100")
	}
	input, err := os.ReadFile(fixture)
	if err != nil {
		t.Fatal(err)
	}
	var f mvbFixture
	if err := json.Unmarshal(input, &f); err != nil || f.Schema != "mollu/batch-094/fixture/v1" ||
		f.Origin != -305 || len(f.Table) != 611 || len(f.Probes) != 54 {
		t.Fatalf("invalid Batch 094 experiment fixture: %v", err)
	}
	parameters := mvbParameters().Compile()
	var arms []mvbArm
	for draw := 0; draw < 2; draw++ {
		enc := tfhe.NewEncryptor(parameters)
		inputs := make([]mvbInput, len(f.Probes))
		for i, probe := range f.Probes {
			word := (uint64(probe.GapWord) << 18) - 1<<49
			ct := enc.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: word})
			if want := int(probe.GapWord >> 32); mvbSigned(mvbModSwitch(word)) != want {
				t.Fatalf("unnoised codec does not map %s to %d", probe.Label, want)
			}
			inputs[i] = mvbInput{Ciphertext: ct, Hash: mvbDigest(ct.Value),
				Noise: int64(mvbDotPhase(ct, enc.SecretKey.LWEKey.Value) - word)}
		}
		for _, decomposition := range [][2]int{{22, 1}, {15, 2}, {8, 6}} {
			t.Logf("starting draw=%d base=%d digits=%d", draw, decomposition[0], decomposition[1])
			arms = append(arms, mvbMeasure(t, draw, decomposition[0], decomposition[1], enc.SecretKey, f, inputs))
			runtime.GC()
		}
	}
	source, err := os.ReadFile("stories_masked_multivalue_test.go")
	if err != nil {
		t.Fatal(err)
	}
	module, err := os.ReadFile("go.sum")
	if err != nil {
		t.Fatal(err)
	}
	executable, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	binary, err := os.ReadFile(executable)
	if err != nil {
		t.Fatal(err)
	}
	receipt := map[string]any{
		"schema": "mollu/batch-094/full-mask/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(input)),
		"source_sha256": fmt.Sprintf("%x", sha256.Sum256(source)), "go_sum_sha256": fmt.Sprintf("%x", sha256.Sum256(module)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)),
		"go":            runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomaxprocs": runtime.GOMAXPROCS(0),
		"gogc": os.Getenv("GOGC"), "degree": mvbDegree, "input_lwe_dimension": parameters.LWEDimension(),
		"glwe_rank": parameters.GLWERank(), "block_size": mvbParameters().BlockSize,
		"input_noise_stddev": parameters.LWEStdDev(), "glwe_noise_stddev": parameters.GLWEStdDev(), "arms": arms,
	}
	file, err := os.OpenFile(output, os.O_WRONLY|os.O_CREATE|os.O_EXCL, 0o644)
	if err != nil {
		t.Fatal(err)
	}
	writer := json.NewEncoder(file)
	writer.SetIndent("", "  ")
	if err := writer.Encode(receipt); err != nil {
		t.Fatal(err)
	}
	if err := file.Close(); err != nil {
		t.Fatal(err)
	}
}

func TestBatch094TorusAddress(t *testing.T) {
	for _, x := range []int64{-(1 << 40), -1 << 32, -1, 0, 1, 1 << 32, (1 << 40) - 1} {
		word := (uint64(x) << 18) - 1<<49
		if got := mvbSigned(mvbModSwitch(word)); got != int(x>>32) {
			t.Fatalf("unnoised gap word %d selects wrong signed exponent %d", x, got)
		}
	}
	// (2 + 3X + 5X² + 7X³)(11 + 13X + 17X² + 19X³) mod X⁴+1.
	if got := int64(mvbConvolutionConstant([]uint64{2, 3, 5, 7}, []uint64{11, 13, 17, 19})); got != -211 {
		t.Fatalf("negacyclic constant coefficient %d", got)
	}
}
