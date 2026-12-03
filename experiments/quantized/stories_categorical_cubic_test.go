package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"math/bits"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

const (
	categoricalStep   = int64(1 << 53)
	categoricalStates = 5
)

var categoricalModes = [...]string{"nearest", "mean", "adaptive"}

// categoricalCut returns the rounded-up coordinates and the sum of
// their signed errors in source word units, including the zero state.
func categoricalCut(fractions [4]int64) (up uint8, sum int64) {
	order := [4]int{0, 1, 2, 3}
	for i := 1; i < len(order); i++ {
		for j := i; j > 0 && fractions[order[j]] > fractions[order[j-1]]; j-- {
			order[j], order[j-1] = order[j-1], order[j]
		}
	}
	for _, f := range fractions {
		sum -= f
	}
	runningSum := sum
	var runningScore, bestScore int64
	var runningUp uint8
	for p, i := range order {
		f := fractions[i]
		if f == 0 {
			break
		}
		runningScore += 2*(-categoricalStates*f-runningSum) + (categoricalStates-1)*categoricalStep
		runningSum += categoricalStep
		runningUp |= 1 << i
		if p+1 < len(order) && fractions[order[p+1]] == f {
			continue
		}
		if runningScore < bestScore {
			up, sum, bestScore = runningUp, runningSum, runningScore
		}
	}
	return
}

func categoricalCompensatedBody(word uint64, sum int64) uint64 {
	// At most 820 mask errors with |error| < 2^53 leave room for
	// the scaled body fraction and half-step in a signed word.
	const divider = categoricalStates * categoricalStep
	remainder := int64(word & (uint64(categoricalStep) - 1))
	numerator := categoricalStates*remainder - sum + divider/2
	adjustment := numerator / divider
	if numerator%divider < 0 {
		adjustment--
	}
	return uint64(int64(word>>53)+adjustment) << 53
}

func categoricalSwitch(dst, src []uint64, mode int) {
	if mode == 0 {
		for i, word := range src {
			dst[i] = cubicRoundTorus(word) << 53
		}
		return
	}
	var sum int64
	for start := 1; start < len(src); start += 4 {
		var fraction [4]int64
		for i := range fraction {
			fraction[i] = int64(src[start+i] & (uint64(categoricalStep) - 1))
		}
		var up uint8
		if mode == 1 {
			for i, f := range fraction {
				sum -= f
				if f >= categoricalStep/2 {
					up |= 1 << i
					sum += categoricalStep
				}
			}
		} else {
			cut, residual := categoricalCut(fraction)
			up = cut
			sum += residual
		}
		for i := range fraction {
			dst[start+i] = ((src[start+i] >> 53) + uint64(up>>i&1)) << 53
		}
	}
	dst[0] = categoricalCompensatedBody(src[0], sum)
}

// categoricalLiftCarry is client-side diagnostic arithmetic. It
// neither supplies the server with the carry nor releases the mask.
func categoricalLiftCarry(sample tfhe.LWECiphertext[uint64], secret []uint64) (phase, carry int64) {
	low := sample.Value[0]
	var high int64
	if int64(low) < 0 {
		high = -1
	}
	for i, active := range secret {
		if active == 0 {
			continue
		}
		word := sample.Value[i+1]
		sum, overflow := bits.Add64(low, word, 0)
		if int64(word) < 0 {
			high--
		}
		low, high = sum, high+int64(overflow)
	}
	phase, carry = int64(low), high
	if phase < 0 {
		carry++
	}
	return
}

type categoricalCubicReading struct {
	CoarseAddress int      `json:"coarse_address"`
	Words         [4]int64 `json:"table_words"`
	Phases        [4]int64 `json:"sample_phases"`
	LiftCarries   [4]int64 `json:"lift_carries"`
	RoundingNS    int64    `json:"rounding_ns"`
	OnlineWallNS  int64    `json:"online_wall_ns"`
	OnlineCPUNS   int64    `json:"online_process_cpu_ns"`
	AllocBytes    uint64   `json:"online_allocated_bytes"`
}

type categoricalCubicProbe struct {
	Label       string                     `json:"label"`
	InputSHA256 string                     `json:"input_sha256"`
	InputNoise  int64                      `json:"input_noise"`
	FirstMode   int                        `json:"first_mode"`
	Modes       [3]categoricalCubicReading `json:"modes"`
}

type categoricalCubicDraw struct {
	Index        int                     `json:"draw"`
	KeySHA256    string                  `json:"key_sha256"`
	KeyBytes     int64                   `json:"serialized_key_bytes"`
	SourceWeight int                     `json:"source_key_weight"`
	Probes       []categoricalCubicProbe `json:"probes"`
}

func categoricalCubicRun(t *testing.T, draw int, f cubicFixture, table [cubicCells][4]int64) categoricalCubicDraw {
	t.Helper()
	parameters := cubicParameters(cubicCoarseN, 15, 2)
	encryptor := tfhe.NewEncryptor(parameters)
	bank := encryptor.GenBlindRotateKeyParallel()
	hash := sha256.New()
	keyBytes, err := bank.WriteTo(hash)
	if err != nil || keyBytes != int64(bank.ByteSize()) {
		t.Fatalf("serialized key size %d, expected %d, error %v", keyBytes, bank.ByteSize(), err)
	}
	key := encryptor.SecretKey
	result := categoricalCubicDraw{Index: draw, KeySHA256: fmt.Sprintf("%x", hash.Sum(nil)), KeyBytes: keyBytes}
	for _, bit := range key.LWELargeKey.Value {
		if bit > 1 {
			t.Fatal("non-binary extraction secret")
		}
		result.SourceWeight += int(bit)
	}
	if len(key.LWEKey.Value) != 820 || len(key.LWELargeKey.Value) != cubicCoarseN {
		t.Fatal("unexpected secret size")
	}
	for i := 0; i < len(key.LWEKey.Value); i += 4 {
		var active uint64
		for _, bit := range key.LWEKey.Value[i : i+4] {
			active += bit
		}
		if active > 1 {
			t.Fatal("short key violates the block sampler contract")
		}
	}
	evaluator := tfhe.NewEvaluator(parameters, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	var luts [4]tfhe.LookUpTable[uint64]
	var samples [4]tfhe.LWECiphertext[uint64]
	for k := range samples {
		luts[k] = tfhe.NewLUT(parameters)
		samples[k] = tfhe.NewLWECiphertextCustom[uint64](cubicCoarseN)
		for i := 0; i < cubicCoarseN; i++ {
			luts[k].Value[0].Coeffs[i] = uint64(table[i/cubicCellWidth][k]) << f.Shifts[k]
		}
	}
	accumulator := tfhe.NewGLWECiphertext(parameters)
	switched := tfhe.NewLWECiphertext(parameters)
	warmup := encryptor.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(f.Probes[0].GapWord)})
	for mode := range categoricalModes {
		categoricalSwitch(switched.Value, warmup.Value, mode)
		for k, lut := range luts {
			evaluator.BlindRotateTo(accumulator, switched, lut)
			accumulator.AsLWECiphertextTo(0, samples[k])
		}
	}
	for i, probe := range f.Probes {
		word := cubicInputWord(probe.GapWord)
		if cubicSigned(int(cubicRoundTorus(word))) != int(probe.GapWord>>35) {
			t.Fatalf("incorrect nominal address for %s", probe.Label)
		}
		packet := encryptor.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: word})
		o := categoricalCubicProbe{
			Label: probe.Label, InputSHA256: mvbDigest(packet.Value), FirstMode: (draw + i) % 3,
			InputNoise: int64(mvbDotPhase(packet, key.LWEKey.Value) - word),
		}
		for position := range categoricalModes {
			mode := (o.FirstMode + position) % len(categoricalModes)
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			begin := time.Now()
			categoricalSwitch(switched.Value, packet.Value, mode)
			switchedAt := time.Now()
			for k, lut := range luts {
				evaluator.BlindRotateTo(accumulator, switched, lut)
				accumulator.AsLWECiphertextTo(0, samples[k])
			}
			done := time.Now()
			cpu = mvbCPU(t) - cpu
			runtime.ReadMemStats(&after)
			address := cubicSigned(int(mvbDotPhase(switched, key.LWEKey.Value) >> 53))
			reading := categoricalCubicReading{
				CoarseAddress: address, Words: table[(address&(cubicCoarseN-1))/cubicCellWidth],
				RoundingNS: switchedAt.Sub(begin).Nanoseconds(), OnlineWallNS: done.Sub(begin).Nanoseconds(),
				OnlineCPUNS: cpu, AllocBytes: after.TotalAlloc - before.TotalAlloc,
			}
			for k, sample := range samples {
				if address < 0 {
					reading.Words[k] = -reading.Words[k]
				}
				phase, carry := categoricalLiftCarry(sample, key.LWELargeKey.Value)
				if phase != int64(mvbDotPhase(sample, key.LWELargeKey.Value)) {
					t.Fatalf("incorrect trusted signed lift for %s lane %d", probe.Label, k)
				}
				reading.Phases[k], reading.LiftCarries[k] = phase, carry
			}
			o.Modes[mode] = reading
		}
		result.Probes = append(result.Probes, o)
	}
	return result
}

func TestBatch102CategoricalCubic(t *testing.T) {
	fixture, output := os.Getenv("MOLLU_B102_FIXTURE"), os.Getenv("MOLLU_B102_RECEIPT")
	if fixture == "" || output == "" {
		t.Skip("requires a pinned Batch 102 public fixture and a new receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("Batch 102 expects GOMAXPROCS=2, GOGC=100 and GOMEMLIMIT=2000MiB")
	}
	fixtureBytes, err := os.ReadFile(fixture)
	if err != nil {
		t.Fatal(err)
	}
	var f cubicFixture
	if err := json.Unmarshal(fixtureBytes, &f); err != nil || f.Schema != "mollu/batch-102/fixture/v1" ||
		f.Origin != -77 || f.Scale != 1<<17 || f.Shifts != [4]uint{46, 46, 48, 50} ||
		len(f.Table) != 155 || len(f.Probes) != 94 {
		t.Fatalf("invalid cubic holdout: %v", err)
	}
	table := cubicFold(t, f)
	var draws [4]categoricalCubicDraw
	for i := range draws {
		t.Logf("fresh paired draw %d", i)
		draws[i] = categoricalCubicRun(t, i, f, table)
		runtime.GC()
	}
	sources := make(map[string]string)
	for _, name := range []string{"stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		contents, err := os.ReadFile(name)
		if err != nil {
			t.Fatal(err)
		}
		sources[name] = fmt.Sprintf("%x", sha256.Sum256(contents))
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
		"schema": "mollu/batch-102/categorical-cubic/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(fixtureBytes)),
		"sources_sha256": sources, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)), "modes": categoricalModes,
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "draws": draws, "degree": cubicCoarseN,
		"base_bits": 15, "digits": 2, "gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"),
		"gomemlimit": os.Getenv("GOMEMLIMIT"),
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

func TestBatch102ExactCut(t *testing.T) {
	for word := 0; word < 8*8*8*8; word++ {
		var fractions [4]int64
		for i := range fractions {
			fractions[i] = int64(word>>(3*i)&7) * (categoricalStep / 8)
		}
		score := func(choice uint8) (int64, int64) {
			var sum, squares int64
			for i, f := range fractions {
				e := 8*int64(choice>>i&1) - f/(categoricalStep/8)
				sum += e
				squares += e * e
			}
			return 5*squares - sum*sum, sum * (categoricalStep / 8)
		}
		up, sum := categoricalCut(fractions)
		best, expected := score(up)
		if sum != expected {
			t.Fatalf("incorrect centered numerator for %v", fractions)
		}
		for choices := uint8(0); choices < 16; choices++ {
			if better, _ := score(choices); better < best {
				t.Fatalf("cut missed optimum for %v", fractions)
			}
		}
	}
	const step = uint64(categoricalStep)
	boundary := []uint64{0, 1, step/2 - 1, step / 2, step - 1, ^uint64(0)}
	for _, body := range boundary {
		if categoricalCompensatedBody(body, 0) != cubicRoundTorus(body)<<53 {
			t.Fatalf("incorrect body tie or wrap for %d", body)
		}
	}
	if got := categoricalCompensatedBody(0, 3*categoricalStep); got != ^(step - 1) {
		t.Fatalf("negative compensated floor was %d", got)
	}
}
