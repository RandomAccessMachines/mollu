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

const raisedCubicDegree = 2048

func raisedCubicParameters(baseBits, digits int) tfhe.Parameters[uint64] {
	literal := mvbParameters()
	literal.PolyRank, literal.LUTSize, literal.LWEDimension = raisedCubicDegree, raisedCubicDegree, 630
	literal.BlockSize = 2
	literal.LWEStdDev, literal.GLWEStdDev = 1.0/(1<<15), 1.0/(1<<50)
	literal.BlindRotateParams.Base, literal.BlindRotateParams.Level = 1<<baseBits, digits
	return literal.Compile()
}

func raisedCut(f [2]int64) (up uint8, sum int64) {
	first, second := 0, 1
	if f[1] > f[0] {
		first, second = second, first
	}
	sum = -f[0] - f[1]
	if f[first] == 0 {
		return
	}
	deltaFirst := 2*(-3*f[first]-sum) + 2*categoricalStep
	deltaBoth := deltaFirst + 2*(-3*f[second]-sum-categoricalStep) + 2*categoricalStep
	if f[second] > 0 && deltaBoth < 0 && (f[first] == f[second] || deltaBoth < deltaFirst) {
		return 3, sum + 2*categoricalStep
	}
	if f[first] != f[second] && deltaFirst < 0 {
		return 1 << first, sum + categoricalStep
	}
	return
}

func raisedCubicSwitch(dst, src []uint64) {
	const divider = 3 * categoricalStep
	var sum int64
	for j := 1; j < len(src); j += 2 {
		f := [2]int64{
			int64(src[j] & (uint64(categoricalStep) - 1)),
			int64(src[j+1] & (uint64(categoricalStep) - 1)),
		}
		up, residual := raisedCut(f)
		sum += residual
		for i := range f {
			dst[j+i] = ((src[j+i] >> 53) + uint64(up>>i&1)) << 53
		}
	}
	body := src[0]
	numerator := 3*int64(body&(uint64(categoricalStep)-1)) - sum + divider/2
	adjustment := numerator / divider
	if numerator%divider < 0 {
		adjustment--
	}
	dst[0] = uint64(int64(body>>53)+adjustment) << 53
}

type raisedCubicProbe struct {
	Label       string                     `json:"label"`
	InputSHA256 string                     `json:"input_sha256"`
	InputNoise  int64                      `json:"input_noise"`
	FirstMode   int                        `json:"first_mode"`
	Modes       [2]categoricalCubicReading `json:"modes"`
}

type raisedCubicDraw struct {
	Index        int                `json:"draw"`
	KeySHA256    [2]string          `json:"key_sha256"`
	KeyBytes     [2]int64           `json:"serialized_key_bytes"`
	SourceWeight int                `json:"source_key_weight"`
	Probes       []raisedCubicProbe `json:"probes"`
}

func raisedCubicRun(t *testing.T, draw int, f cubicFixture, table [cubicCells][4]int64) raisedCubicDraw {
	t.Helper()
	params := [2]tfhe.Parameters[uint64]{raisedCubicParameters(15, 2), raisedCubicParameters(11, 3)}
	client := tfhe.NewEncryptor(params[0])
	issuers := [2]*tfhe.Encryptor[uint64]{client, tfhe.NewEncryptorWithKey(params[1], client.SecretKey)}
	result := raisedCubicDraw{Index: draw}
	var evaluators [2]*tfhe.Evaluator[uint64]
	for i, issuer := range issuers {
		bank := issuer.GenBlindRotateKeyParallel()
		digest := sha256.New()
		bytes, err := bank.WriteTo(digest)
		if err != nil || bytes != int64(bank.ByteSize()) {
			t.Fatalf("bad bank length %d error %v", bytes, err)
		}
		result.KeyBytes[i], result.KeySHA256[i] = bytes, fmt.Sprintf("%x", digest.Sum(nil))
		evaluators[i] = tfhe.NewEvaluator(params[i], tfhe.EvaluationKey[uint64]{BlindRotateKey: bank})
	}
	secret := client.SecretKey
	if len(secret.LWEKey.Value) != 630 || len(secret.LWELargeKey.Value) != raisedCubicDegree {
		t.Fatal("wrong screened secret geometry")
	}
	for i := 0; i < len(secret.LWEKey.Value); i += 2 {
		if secret.LWEKey.Value[i]+secret.LWEKey.Value[i+1] > 1 {
			t.Fatal("trimmed key left the two-coordinate block support")
		}
	}
	for _, bit := range secret.LWELargeKey.Value {
		if bit > 1 {
			t.Fatal("non-binary long secret")
		}
		result.SourceWeight += int(bit)
	}
	luts := [2]tfhe.LookUpTable[uint64]{tfhe.NewLUT(params[0]), tfhe.NewLUT(params[0])}
	for i := 0; i < cubicCoarseN; i++ {
		for k, value := range table[i/cubicCellWidth] {
			luts[k/2].Value[0].Coeffs[2*i+k%2] = uint64(value) << f.Shifts[k]
		}
	}
	switched := tfhe.NewLWECiphertext(params[0])
	accumulator := tfhe.NewGLWECiphertext(params[0])
	var samples [4]tfhe.LWECiphertext[uint64]
	for i := range samples {
		samples[i] = tfhe.NewLWECiphertextCustom[uint64](raisedCubicDegree)
	}
	runLookup := func(evaluator *tfhe.Evaluator[uint64]) {
		for j, lut := range luts {
			evaluator.BlindRotateTo(accumulator, switched, lut)
			for k := 0; k < 2; k++ {
				accumulator.AsLWECiphertextTo(k, samples[2*j+k])
			}
		}
	}
	warmup := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: cubicInputWord(f.Probes[0].GapWord)})
	raisedCubicSwitch(switched.Value, warmup.Value)
	for _, evaluator := range evaluators {
		runLookup(evaluator)
	}
	for i, probe := range f.Probes {
		word := cubicInputWord(probe.GapWord)
		packet := client.EncryptLWEPlaintext(tfhe.LWEPlaintext[uint64]{Value: word})
		o := raisedCubicProbe{Label: probe.Label, InputSHA256: mvbDigest(packet.Value), FirstMode: (draw + i) % 2,
			InputNoise: int64(mvbDotPhase(packet, secret.LWEKey.Value) - word)}
		for p := range evaluators {
			mode := (o.FirstMode + p) % 2
			var before, after runtime.MemStats
			runtime.ReadMemStats(&before)
			cpu := mvbCPU(t)
			start := time.Now()
			raisedCubicSwitch(switched.Value, packet.Value)
			rounded := time.Now()
			runLookup(evaluators[mode])
			end := time.Now()
			cpu = mvbCPU(t) - cpu
			runtime.ReadMemStats(&after)
			for _, word := range switched.Value {
				if evaluators[mode].ModSwitch(word) != 2*int(word>>53) {
					t.Fatal("backend left the even address lattice")
				}
			}
			address := cubicSigned(int(mvbDotPhase(switched, secret.LWEKey.Value) >> 53))
			m := categoricalCubicReading{CoarseAddress: address, Words: table[(address&(cubicCoarseN-1))/cubicCellWidth],
				RoundingNS: rounded.Sub(start).Nanoseconds(), OnlineWallNS: end.Sub(start).Nanoseconds(),
				OnlineCPUNS: cpu, AllocBytes: after.TotalAlloc - before.TotalAlloc}
			for k, sample := range samples {
				if address < 0 {
					m.Words[k] = -m.Words[k]
				}
				phase, carry := categoricalLiftCarry(sample, secret.LWELargeKey.Value)
				if phase != int64(mvbDotPhase(sample, secret.LWELargeKey.Value)) {
					t.Fatal("incorrect trusted carry")
				}
				m.Phases[k], m.LiftCarries[k] = phase, carry
			}
			o.Modes[mode] = m
		}
		result.Probes = append(result.Probes, o)
	}
	return result
}

func TestBatch106RaisedCubic(t *testing.T) {
	fixture, output := os.Getenv("MOLLU_B106_FIXTURE"), os.Getenv("MOLLU_B106_RECEIPT")
	if fixture == "" || output == "" {
		t.Skip("requires the pinned Batch 102 fixture and a new Batch 106 receipt")
	}
	if runtime.GOMAXPROCS(0) != 2 || os.Getenv("GOGC") != "100" || os.Getenv("GOMEMLIMIT") != "2000MiB" {
		t.Fatal("Batch 106 expects GOMAXPROCS=2, GOGC=100, GOMEMLIMIT=2000MiB")
	}
	fixtureBytes, err := os.ReadFile(fixture)
	if err != nil {
		t.Fatal(err)
	}
	var f cubicFixture
	if err := json.Unmarshal(fixtureBytes, &f); err != nil || f.Schema != "mollu/batch-102/fixture/v1" ||
		f.Origin != -77 || f.Scale != 1<<17 || f.Shifts != [4]uint{46, 46, 48, 50} ||
		len(f.Probes) != 94 || len(f.Table) != 155 {
		t.Fatalf("invalid cubic fixture: %v", err)
	}
	table := cubicFold(t, f)
	var draws [2]raisedCubicDraw
	for i := range draws {
		t.Logf("raised profile draw %d", i)
		draws[i] = raisedCubicRun(t, i, f, table)
		runtime.GC()
	}
	hashes := make(map[string]string)
	for _, name := range []string{"stories_raised_cubic_test.go", "stories_categorical_cubic_test.go", "stories_interleaved_cubic_test.go", "stories_masked_multivalue_test.go", "go.sum"} {
		raw, err := os.ReadFile(name)
		if err != nil {
			t.Fatal(err)
		}
		hashes[name] = fmt.Sprintf("%x", sha256.Sum256(raw))
	}
	executable, err := os.Executable()
	if err != nil {
		t.Fatal(err)
	}
	bytes, err := os.ReadFile(executable)
	if err != nil {
		t.Fatal(err)
	}
	receipt := map[string]any{
		"schema": "mollu/batch-106/raised-cubic/v1", "fixture_sha256": fmt.Sprintf("%x", sha256.Sum256(fixtureBytes)),
		"binary_sha256": fmt.Sprintf("%x", sha256.Sum256(bytes)), "sources_sha256": hashes, "modes": []string{"d2", "d3"},
		"draws": draws, "go": runtime.Version(), "os": runtime.GOOS, "arch": runtime.GOARCH, "gomemlimit": os.Getenv("GOMEMLIMIT"),
		"gogc": os.Getenv("GOGC"), "gomaxprocs": runtime.GOMAXPROCS(0), "degree": raisedCubicDegree, "rank": 1,
		"short_dim": 630, "block_size": 2, "log2_lwe_sigma": -15, "log2_glwe_sigma": -50,
		"gadget_base_bits": [2]int{15, 11}, "gadget_digits": [2]int{2, 3}, "rotations_per_head": 2,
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

func TestBatch106ExactPairCut(t *testing.T) {
	for i := int64(0); i < 16; i++ {
		for j := int64(0); j < 16; j++ {
			f := [2]int64{i * (categoricalStep / 16), j * (categoricalStep / 16)}
			score := func(up uint8) int64 {
				a, b := int64(up&1)*16-i, int64(up>>1&1)*16-j
				return 3*(a*a+b*b) - (a+b)*(a+b)
			}
			up, sum := raisedCut(f)
			if sum != (int64(up&1)+int64(up>>1&1))*categoricalStep-f[0]-f[1] {
				t.Fatalf("incorrect adjusted sum for %v", f)
			}
			for other := uint8(0); other < 4; other++ {
				if score(other) < score(up) {
					t.Fatalf("nonminimal cut for %v", f)
				}
			}
		}
	}
}
