package quantized

import (
	"crypto/sha256"
	"encoding/json"
	"fmt"
	"os"
	"runtime"
	"testing"
	"time"

	"github.com/sp301415/tfhe-go/tfhe"
)

const (
	cubicCoarseN   = 1024
	cubicCellWidth = 8
	cubicCells     = cubicCoarseN / cubicCellWidth
)

type cubicFixture struct {
	Schema string     `json:"schema"`
	Origin int        `json:"signed_origin"`
	Table  [][4]int64 `json:"table"`
	Shifts [4]uint    `json:"torus_shifts"`
	Scale  int64      `json:"coefficient_scale"`
	Probes []mvbProbe `json:"probes"`
}

type cubicObservation struct {
	Label          string   `json:"label"`
	InputSHA256    string   `json:"input_sha256"`
	InputNoise     int64    `json:"input_noise"`
	CoarseAddress  int      `json:"coarse_address"`
	Words          [4]int64 `json:"table_words"`
	Phases         [4]int64 `json:"sample_phases"`
	OnlineWallNS   int64    `json:"online_wall_ns"`
	OnlineCPUNS    int64    `json:"online_process_cpu_ns"`
	AllocatedBytes uint64   `json:"online_allocated_bytes"`
}

type cubicArm struct {
	Draw         int                `json:"draw"`
	Degree       int                `json:"degree"`
	BaseBits     int                `json:"base_bits"`
	Digits       int                `json:"digits"`
	Rotations    int                `json:"rotations_per_head"`
	KeyBytes     int64              `json:"serialized_key_bytes"`
	KeySHA256    string             `json:"key_sha256"`
	KeyGenWallNS int64              `json:"keygen_wall_ns"`
	Observations []cubicObservation `json:"observations"`
}

func cubicRoundTorus(x uint64) uint64 {
	return ((x >> 53) + ((x >> 52) & 1)) & (2*cubicCoarseN - 1)
}

func cubicSigned(r int) int {
	return ((r + cubicCoarseN) & (2*cubicCoarseN - 1)) - cubicCoarseN
}

func cubicInputWord(gap int64) uint64 {
	return (uint64(gap) << 18) - (1 << 52)
}

func cubicFold(t *testing.T, f cubicFixture) [cubicCells][4]int64 {
	t.Helper()
	var table [cubicCells][4]int64
	var set [cubicCells]bool
	for i, row := range f.Table {
		j := (i + f.Origin) & (2*cubicCells - 1)
		if j >= cubicCells {
			for k := range row {
				row[k] = -row[k]
			}
		}
		j &= cubicCells - 1
		if set[j] && table[j] != row {
			t.Fatalf("disagreeing signed cell %d", i)
		}
		table[j], set[j] = row, true
	}
	for _, present := range set {
		if !present {
			t.Fatal("missing coarse cell")
		}
	}
	return table
}

func cubicParameters(n, baseBits, digits int) tfhe.Parameters[uint64] {
	literal := mvbParameters()
	literal.PolyRank, literal.LUTSize = n, n
	literal.BlindRotateParams.Base, literal.BlindRotateParams.Level = 1<<baseBits, digits
	return literal.Compile()
}

func cubicRunArm(t *testing.T, draw, degree, baseBits, digits int, key tfhe.SecretKey[uint64],
	f cubicFixture, table [cubicCells][4]int64, inputs []mvbInput) cubicArm {
	t.Helper()
	params := cubicParameters(degree, baseBits, digits)
	enc := tfhe.NewEncryptorWithKey(params, key)
	start := time.Now()
	bank := enc.GenBlindRotateKeyParallel()
	keygen := time.Since(start).Nanoseconds()
	digest := sha256.New()
	bytes, err := bank.WriteTo(digest)
	if err != nil || bytes != int64(bank.ByteSize()) {
		t.Fatalf("serialized key bytes %d, expected %d, error %v", bytes, bank.ByteSize(), err)
	}
	factor := degree / cubicCoarseN
	arm := cubicArm{Draw: draw, Degree: degree, BaseBits: baseBits, Digits: digits, Rotations: 4 / factor,
		KeyGenWallNS: keygen, KeyBytes: bytes, KeySHA256: fmt.Sprintf("%x", digest.Sum(nil))}
	eval := tfhe.NewEvaluator(params, tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	luts := make([]tfhe.LookUpTable[uint64], arm.Rotations)
	accumulators := make([]tfhe.GLWECiphertext[uint64], arm.Rotations)
	for i := range luts {
		luts[i] = tfhe.NewLUT(params)
		accumulators[i] = tfhe.NewGLWECiphertext(params)
	}
	for i := 0; i < cubicCoarseN; i++ {
		for k, word := range table[i/cubicCellWidth] {
			encoded := uint64(word) << f.Shifts[k]
			if int64(encoded)>>f.Shifts[k] != word || int64(encoded) > 1<<62 || int64(encoded) < -(1<<62) {
				t.Fatalf("unsafe encoding for lane %d at coefficient %d", k, i)
			}
			luts[k/factor].Value[0].Coeffs[i*factor+k%factor] = encoded
		}
	}
	samples := [4]tfhe.LWECiphertext[uint64]{}
	for i := range samples {
		samples[i] = tfhe.NewLWECiphertextCustom[uint64](degree)
	}
	phase := tfhe.NewGLWEPlaintext(params)
	rounded := tfhe.NewLWECiphertext(params)
	roundInput := func(ct tfhe.LWECiphertext[uint64]) {
		for i, x := range ct.Value {
			rounded.Value[i] = cubicRoundTorus(x) << 53
		}
	}
	sampleAddress := func() (address int) {
		for i, word := range rounded.Value {
			exponent := int(word >> 53)
			if eval.ModSwitch(word) != factor*exponent {
				t.Fatal("backend left the aligned coarse address")
			}
			if i == 0 || key.LWEKey.Value[i-1] == 1 {
				address += exponent
			}
		}
		return cubicSigned(address)
	}
	evaluate := func() {
		for i, lut := range luts {
			eval.BlindRotateTo(accumulators[i], rounded, lut)
		}
		for k, sample := range samples {
			accumulators[k/factor].AsLWECiphertextTo(k%factor, sample)
		}
	}
	roundInput(inputs[0].Ciphertext)
	evaluate()
	for i, input := range inputs {
		probe := f.Probes[i]
		o := cubicObservation{Label: probe.Label, InputSHA256: input.Hash, InputNoise: input.Noise}
		var before, after runtime.MemStats
		runtime.ReadMemStats(&before)
		cpu := mvbCPU(t)
		start = time.Now()
		roundInput(input.Ciphertext)
		evaluate()
		o.OnlineWallNS = time.Since(start).Nanoseconds()
		o.OnlineCPUNS = mvbCPU(t) - cpu
		runtime.ReadMemStats(&after)
		o.AllocatedBytes = after.TotalAlloc - before.TotalAlloc
		address := sampleAddress()
		o.CoarseAddress = address
		tableIndex := ((address & (cubicCoarseN - 1)) / cubicCellWidth)
		o.Words = table[tableIndex]
		for j, acc := range accumulators {
			enc.DecryptGLWEPhaseTo(phase, acc)
			for k := 0; k < factor; k++ {
				lane := j*factor + k
				o.Phases[lane] = int64(mvbDotPhase(samples[lane], key.LWELargeKey.Value))
				if o.Phases[lane] != int64(phase.Value.Coeffs[k]) {
					t.Fatalf("the LWE sample and GLWE coefficient differ for %s lane %d", probe.Label, lane)
				}
				if address < 0 {
					o.Words[lane] = -o.Words[lane]
				}
			}
		}
		arm.Observations = append(arm.Observations, o)
	}
	return arm
}

func TestBatch097InterleavedCubic(t *testing.T) {
	fixture, output := os.Getenv("MOLLU_B097_FIXTURE"), os.Getenv("MOLLU_B097_RECEIPT")
	if fixture == "" || output == "" {
		t.Skip("requires a pinned Batch 097 public fixture and a new receipt path")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" {
		t.Fatal("Batch 097 expects GOMAXPROCS=2 and GOGC=100")
	}
	fixtureBytes, err := os.ReadFile(fixture)
	if err != nil {
		t.Fatal(err)
	}
	var f cubicFixture
	if err := json.Unmarshal(fixtureBytes, &f); err != nil || f.Schema != "mollu/batch-097/fixture/v1" ||
		f.Origin != -77 || f.Scale != 1<<17 || len(f.Table) != 155 || len(f.Probes) != 54 {
		t.Fatalf("invalid cubic fixture: %v", err)
	}
	table := cubicFold(t, f)
	var arms []cubicArm
	for draw := 0; draw < 2; draw++ {
		small := tfhe.NewEncryptor(cubicParameters(cubicCoarseN, 15, 2))
		large := tfhe.NewEncryptor(cubicParameters(cubicCoarseN*4, 15, 2))
		copy(large.SecretKey.LWEKey.Value, small.SecretKey.LWEKey.Value)
		large.PolyEvaluator.FwdFFTTo(large.SecretKey.FFTGLWEKey.Value[0], large.SecretKey.GLWEKey.Value[0])
		keys := [2]tfhe.SecretKey[uint64]{small.SecretKey, large.SecretKey}
		degrees := [2]int{cubicCoarseN, cubicCoarseN * 4}
		inputs := make([]mvbInput, len(f.Probes))
		for i, probe := range f.Probes {
			word := cubicInputWord(probe.GapWord)
			encrypted := small.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: word})
			if cubicSigned(int(cubicRoundTorus(word))) != int(probe.GapWord>>35) {
				t.Fatalf("bad exact codec for %s", probe.Label)
			}
			inputs[i] = mvbInput{Ciphertext: encrypted, Hash: mvbDigest(encrypted.Value),
				Noise: int64(mvbDotPhase(encrypted, small.SecretKey.LWEKey.Value) - word)}
		}
		for profile, decomposition := range [][2]int{{15, 2}, {12, 3}} {
			for n := range degrees {
				i := (draw + profile + n) % 2
				t.Logf("draw=%d degree=%d basebits=%d digits=%d", draw, degrees[i], decomposition[0], decomposition[1])
				arms = append(arms, cubicRunArm(t, draw, degrees[i], decomposition[0], decomposition[1], keys[i], f, table, inputs))
				runtime.GC()
			}
		}
	}
	sourceDigests := make(map[string]string)
	for _, name := range []string{"stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		contents, err := os.ReadFile(name)
		if err != nil {
			t.Fatal(err)
		}
		sourceDigests[name] = fmt.Sprintf("%x", sha256.Sum256(contents))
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
		"schema": "mollu/batch-097/direct-cubic/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(fixtureBytes)),
		"sources_sha256": sourceDigests, "binary_sha256": fmt.Sprintf("%x", sha256.Sum256(binary)),
		"go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH,
		"gomaxprocs": runtime.GOMAXPROCS(0), "gogc": os.Getenv("GOGC"), "gomemlimit": os.Getenv("GOMEMLIMIT"), "arms": arms,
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

func TestBatch097CoarseAddress(t *testing.T) {
	for _, gap := range []int64{-(19 << 40), -(1 << 35) - 1, -(1 << 35), -1, 0, 1, 1 << 35, 19 << 40} {
		address := cubicRoundTorus(cubicInputWord(gap))
		if cubicSigned(int(address)) != int(gap>>35) || cubicRoundTorus(address<<53) != address {
			t.Fatalf("coarse address did not preserve floor and align for %d", gap)
		}
	}
}
